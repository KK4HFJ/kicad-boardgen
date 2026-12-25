"""Gates for run.py: a check only counts if KiCad really ran, on the files you are about to send out.

What each one stops (all found on 2026-12-22):
  kicad()       KiCad crashes, an old report is still there, and the old "0 violations" is read as today's result
  strict_copy() "--severity-all" leaves out every check whose severity is "ignore", and KiCad ignores nine by default
  waived()      a finding is accepted only with a written reason, an approver, a date and a maximum count. For 3D bodies
                and sign-offs, `match` must quote the finding ("J1 by 0.57 mm"), so a waiver cannot cover a bigger fault
  record/need   the board is edited after its checks and exported anyway
  signoff()     a drawn or converted footprint, or a part's lifecycle, that nobody checked
  fab_check()   an empty or incomplete Gerber zip, or one that does not match the board
Never edit these to get a pass. Fix the board, or have the project owner approve a waiver in gen/waivers.json."""
import datetime, glob, hashlib, json, os, re, shutil, subprocess, tempfile, zipfile, fnmatch
from .sexp import parse, find, find1

ERC_IGNORED = ['single_global_label', 'footprint_filter', 'simulation_model_issue', 'four_way_junction']      # KiCad 10 defaults
DRC_IGNORED = ['missing_courtyard', 'footprint_filters_mismatch', 'footprint_type_mismatch',
               'tuning_profile_track_geometries', 'track_not_centered_on_via']
STATUS_DAYS = 30          # a part's lifecycle status goes stale after this


class Gate(SystemExit):
    """Stops the pipeline with a message and a nonzero exit code."""


def kicad(cmd, outputs, cwd=None):
    """Run kicad-cli. Old outputs are deleted first; a nonzero exit or a missing or empty output stops the pipeline."""
    for o in outputs:
        if os.path.exists(o): os.remove(o)
    r = subprocess.run(cmd, capture_output=True, text=True, errors='replace', cwd=cwd)
    text = '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'memory leak' not in l and 'image handler' not in l)
    what = ' '.join(map(str, cmd[1:4]))
    if r.returncode: raise Gate('KICAD FAILED (%s, exit %d): no result.\n%s' % (what, r.returncode, text[-1500:]))
    for o in outputs:
        if not os.path.exists(o) or not os.path.getsize(o):
            raise Gate('KICAD WROTE NOTHING (%s): %s is missing or empty.\n%s' % (what, o, text[-1500:]))
    return text


def report(path, keys):
    try: d = json.load(open(path, encoding='utf-8'))
    except ValueError: raise Gate('%s is not a readable report' % path)
    missing = [k for k in keys if k not in d]
    if missing: raise Gate('%s has no %s: not a complete report' % (path, ', '.join(missing)))
    return d


# ---------------- ignored checks and waivers ----------------
def strict_copy(proj, name, dest):
    """Copy the project with every ignored check raised to a warning and every exclusion cleared. The project is untouched."""
    skip = shutil.ignore_patterns('out', 'route', 'snapshots', '__pycache__', '.history', '*.lck')
    d = os.path.join(dest, name); shutil.copytree(proj, d, ignore=skip)
    pro = os.path.join(d, name + '.kicad_pro'); p = json.load(open(pro, encoding='utf-8'))
    ds = p.setdefault('board', {}).setdefault('design_settings', {})
    erc = p.setdefault('erc', {}); erc.setdefault('meta', {'version': 0})
    for block, known in ((ds, DRC_IGNORED), (erc, ERC_IGNORED)):
        sev = block.setdefault('rule_severities', {})
        for k in known: sev.setdefault(k, 'ignore')
        for k, v in sev.items():
            if v == 'ignore': sev[k] = 'warning'
    ds['drc_exclusions'] = []; erc['erc_exclusions'] = []
    json.dump(p, open(pro, 'w', encoding='utf-8'), indent=2)
    return d


def waivers(proj):
    f = os.path.join(proj, 'gen', 'waivers.json')
    w = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else []
    for x in w:
        lack = [k for k in ('check', 'reason', 'approved_by', 'date', 'max') if not x.get(k) and x.get(k) != 0]
        if str(x.get('check', '')).startswith(('clearance:', 'signoff:')) and not x.get('match'): lack.append('match')      # name the part and the amount
        if lack: raise Gate('gen/waivers.json: the entry for %s has no %s' % (x.get('check', '?'), ', '.join(lack)))
    return w


def waived(proj, found, prefix):
    """found: [(check, text)]. Prints every finding; returns those no waiver covers."""
    left, ws = [], [w for w in waivers(proj) if w['check'].startswith(prefix)]
    hits = lambda w: [t for c, t in found if prefix + c == w['check'] and w.get('match', '') in t]
    for c, text in found:
        w = next((w for w in ws if w['check'] == prefix + c and w.get('match', '') in text and len(hits(w)) <= w['max']), None)
        if w: print('   waived  %s%s: %s  [%s, %s: %s]' % (prefix, c, text, w['approved_by'], w['date'], w['reason']))
        else: left.append((c, text)); print('   FOUND   %s%s: %s' % (prefix, c, text))
    return left


# ---------------- results are tied to the files they were run on ----------------
def digest(*paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(os.path.basename(p).encode()); h.update(open(p, 'rb').read() if os.path.exists(p) else b'absent')
    return h.hexdigest()

def _checks(proj): return os.path.join(proj, 'out', 'checks.json')

def retire(proj):
    """The last fab zip is not for upload until export passes again."""
    for z in glob.glob(os.path.join(glob.escape(proj), 'out', '*-gerbers.zip')): os.replace(z, z + '.OLD')

def begin(proj, step):
    """Forget the last result before trying again, so a crash cannot leave an old pass behind."""
    f = _checks(proj); d = json.load(open(f)) if os.path.exists(f) else {}
    if d.pop(step, None): json.dump(d, open(f, 'w'), indent=1)
    retire(proj)

def record(proj, step, *files):
    f = _checks(proj); d = json.load(open(f)) if os.path.exists(f) else {}
    d[step] = {'files': [os.path.relpath(p, proj) for p in files], 'sha256': digest(*files), 'time': datetime.datetime.now().isoformat(timespec='seconds')}
    json.dump(d, open(f, 'w'), indent=1)

def need(proj, steps):
    f = _checks(proj); d = json.load(open(f)) if os.path.exists(f) else {}
    bad = []
    for s in steps:
        if s not in d: bad.append('%s has not passed' % s)
        elif digest(*[os.path.join(proj, p) for p in d[s]['files']]) != d[s]['sha256']: bad.append('%s passed on older files' % s)
    if bad: retire(proj); raise Gate('NOT EXPORTED: ' + '; '.join(bad) + '. Run those steps again.')


# ---------------- parts and footprints ----------------
def circuit_id(netlist):
    """Short fingerprint of the circuit itself: parts, values and which pins share a net. Dates, net names and footprints
    don't count, so only a real circuit change alters it."""
    root = parse(open(netlist, encoding='utf-8').read())[0]
    parts = sorted((str(find1(c, 'ref')[1]), str(find1(c, 'value')[1])) for c in find(find1(root, 'components'), 'comp'))
    nets = sorted(sorted('%s.%s' % (find1(n, 'ref')[1], find1(n, 'pin')[1]) for n in find(net, 'node')) for net in find(find1(root, 'nets'), 'net'))
    return hashlib.sha256(json.dumps([parts, nets]).encode()).hexdigest()[:12]

def circuit(proj, netlist, so):
    """A project without gen/simtest.py needs a written check of what the circuit does, made on this circuit."""
    if os.path.exists(os.path.join(proj, 'gen', 'simtest.py')): return []
    now, c = circuit_id(netlist), so.get('circuit') or {}
    lack = [k for k in ('does', 'checked_against', 'by', 'date') if not c.get(k)]
    try: datetime.date.fromisoformat(c.get('date') or '2000-01-01')
    except ValueError: lack.append('a date as YYYY-MM-DD')
    if not c: why = 'no simulation and no written check of what the circuit does'
    elif lack: why = 'the written check has no ' + ', '.join(lack)
    elif c.get('circuit') != now: why = 'the circuit has changed since it was checked (or the check has no circuit number)'
    else: return []
    return [('circuit', why + '. This circuit is ' + now)]

def signoff(proj, netlist, extra):
    """gen/signoff.json: {"parts": {mpn: {status, source, date}}, "footprints": {"lib:name": {checked_against, by, date}},
    "circuit": {does, checked_against, by, date, circuit}}. The last is for a project without a simulation: what the circuit must
    do at power-up, reset and each input, and what that was checked against.
    Every part on the board needs an MPN with a recent lifecycle status. Every footprint that is not from KiCad's own
    library (drawn, converted or edited) needs a check of all its dimensions against the datasheet drawing."""
    f = os.path.join(proj, 'gen', 'signoff.json')
    so = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
    tbl = os.path.join(proj, 'fp-lib-table')
    own = set(re.findall(r'\(name\s+"?([^")]+)"?\)', open(tbl, encoding='utf-8').read())) if os.path.exists(tbl) else set()
    parts, fps = {}, {}
    for c in find(find1(parse(open(netlist, encoding='utf-8').read())[0], 'components'), 'comp'):
        ref, value = find1(c, 'ref')[1], find1(c, 'value')[1]; fp = find1(c, 'footprint'); fp = fp[1] if fp else ''
        fps.setdefault(fp, []).append(ref)
        if ref.startswith(('H', 'TP', 'FID', '#')): continue
        flds = {find1(x, 'name')[1]: (x[2] if len(x) > 2 else '') for x in find(find1(c, 'fields') or [], 'field')}
        e = extra.get((value, fp)) or extra.get((value, '')) or {}
        parts.setdefault(e.get('MPN') or flds.get('MPN') or 'NO MPN: ' + value, []).append(ref)
    bad, today = circuit(proj, netlist, so), datetime.date.today()
    def age(x):
        try: return (today - datetime.date.fromisoformat(x.get('date', ''))).days
        except ValueError: return None
    for mpn, refs in sorted(parts.items()):
        s = so.get('parts', {}).get(mpn, {}); who = '%s (%s)' % (mpn, ' '.join(refs[:4]) + (' ...' if len(refs) > 4 else ''))
        if mpn.startswith('NO MPN'): bad.append(('part', who + ': no manufacturer part number'))
        elif s.get('status') != 'active': bad.append(('part', '%s: lifecycle status is %r, needs "active"' % (who, s.get('status'))))
        elif not s.get('source') or age(s) is None: bad.append(('part', who + ': status has no source or date'))
        elif age(s) > STATUS_DAYS: bad.append(('part', '%s: status is %d days old, look it up again' % (who, age(s))))
    for fp, refs in sorted(fps.items()):
        if fp.split(':')[0] in own:
            s = so.get('footprints', {}).get(fp, {})
            if not s.get('checked_against') or not s.get('by') or age(s) is None:
                bad.append(('footprint', '%s (%s): not checked against its datasheet drawing' % (fp, ' '.join(refs[:4]))))
    print('signoff: %d part numbers, %d footprints (%d not from KiCad)' % (len(parts), len(fps), sum(fp.split(':')[0] in own for fp in fps)))
    return bad


# ---------------- fabrication files ----------------
LAYERS = {'.gtl': 'top copper', '.gbl': 'bottom copper', '.gts': 'top mask', '.gbs': 'bottom mask', '.gto': 'top silkscreen',
          '.gbo': 'bottom silkscreen', '.gm1': 'board outline'}

def _outline(text):
    m = re.search(r'%FS[LT]AX\d(\d)Y\d(\d)\*%', text); s = 10 ** int(m.group(1)); x = y = 0; xs, ys = [], []
    for l in text.splitlines():
        if not re.match(r'^(G0[123])?(X-?\d+)?(Y-?\d+)?(I-?\d+)?(J-?\d+)?D0[12]\*$', l): continue
        mx, my = re.search(r'X(-?\d+)', l), re.search(r'Y(-?\d+)', l)
        x = int(mx.group(1)) / s if mx else x; y = int(my.group(1)) / s if my else y
        xs.append(x); ys.append(y)
    return (max(xs) - min(xs), max(ys) - min(ys)) if xs else (0, 0)

def _holes_drill(text):
    body = text.split('%', 1)[-1]
    return len(re.findall(r'^X[-\d.]+Y[-\d.]+', body, re.M)) + len(re.findall(r'^M15', body, re.M))

def board_facts(pcb):
    """(holes, width, height) from the .kicad_pcb: vias plus every drilled pad, and the Edge.Cuts extents."""
    root = parse(open(pcb, encoding='utf-8').read())[0]
    holes = len(find(root, 'via')); xs, ys = [], []
    for fp in find(root, 'footprint'): holes += sum(1 for p in find(fp, 'pad') if find1(p, 'drill'))
    for g in ('gr_line', 'gr_arc', 'gr_rect', 'gr_circle', 'gr_poly'):
        for s in find(root, g):
            if find1(s, 'layer') and str(find1(s, 'layer')[1]) == 'Edge.Cuts':
                pts = [find1(s, k) for k in ('start', 'mid', 'end') if find1(s, k)]
                if g == 'gr_circle':
                    c, e = find1(s, 'center'), find1(s, 'end'); r = ((float(c[1]) - float(e[1])) ** 2 + (float(c[2]) - float(e[2])) ** 2) ** .5
                    pts = [[0, float(c[1]) - r, float(c[2]) - r], [0, float(c[1]) + r, float(c[2]) + r]]
                if g == 'gr_poly': pts = find(find1(s, 'pts'), 'xy')
                xs += [float(p[1]) for p in pts]; ys += [float(p[2]) for p in pts]
    return holes, (max(xs) - min(xs) if xs else 0), (max(ys) - min(ys) if ys else 0)

def track_widths(proj, name):
    """(too thin, narrowed): routed tracks below the board minimum, and those below their net class width.
    Freerouting can narrow a track to squeeze it through and still report 0 violations."""
    p = json.load(open(os.path.join(proj, name + '.kicad_pro'), encoding='utf-8')); ns = p.get('net_settings', {})
    least = p.get('board', {}).get('design_settings', {}).get('rules', {}).get('min_track_width', 0)
    width = {c['name']: c.get('track_width') for c in ns.get('classes', [])}
    def want(net):
        named = [width.get(x['netclass']) for x in ns.get('netclass_patterns') or [] if fnmatch.fnmatchcase(net, x['pattern'])]
        return max([w for w in named if w] or [width.get('Default') or 0])
    root = parse(open(os.path.join(proj, name + '.kicad_pcb'), encoding='utf-8').read())[0]
    names = {str(n[1]): str(n[2]) for n in find(root, 'net') if len(n) > 2}      # older boards give nets by number
    thin, narrow = {}, {}
    for s in find(root, 'segment') + find(root, 'arc'):
        w = float(find1(s, 'width')[1]); n = find1(s, 'net'); net = str(n[-1]) if n else ''; net = names.get(net, net)
        a, b = find1(s, 'start'), find1(s, 'end'); mm = ((float(a[1]) - float(b[1])) ** 2 + (float(a[2]) - float(b[2])) ** 2) ** .5
        for box, limit in ((thin, least), (narrow, want(net))):
            if w < limit - 1e-4: box.setdefault((net, w, limit), []).append(mm)
    say = lambda box: ['%s: %.3f mm, should be %.2f (%d pieces, %.1f mm long)' % (*k, len(v), sum(v)) for k, v in sorted(box.items())]
    return say(thin), say(narrow)

def zip_check(zpath, proj, name):
    """The project zip must hold everything needed to repeat the checks: sign-offs, waivers and the project's own 3D models."""
    have = set(zipfile.ZipFile(zpath).namelist()); want = {'gen/' + f for f in ('signoff.json', 'waivers.json')}
    for m in re.findall(r'\(model "\$\{KIPRJMOD\}/([^"]+)"', open(os.path.join(proj, name + '.kicad_pcb'), encoding='utf-8').read()):
        want |= {m} | {os.path.splitext(m)[0] + e for e in ('.step', '.stp')}
    return sorted(w for w in want if os.path.exists(os.path.join(proj, w)) and name + '/' + w not in have)

def fab_check(zpath, pcb):
    """Open the zip that will be uploaded and compare it with the board. Returns a list of problems."""
    if not os.path.exists(zpath): return ['there is no zip at ' + zpath]
    z = zipfile.ZipFile(zpath); files = {n: z.read(n).decode('latin-1') for n in z.namelist()}
    bad, holes, (bh, bw, bt) = [], 0, board_facts(pcb)
    for ext, what in LAYERS.items():
        hit = [n for n in files if n.lower().endswith(ext)]
        if len(hit) != 1: bad.append('%s: expected one %s file, found %d' % (what, ext, len(hit)))
        elif 'M02*' not in files[hit[0]]: bad.append('%s is cut short (no end-of-file mark)' % hit[0])
        elif ext in ('.gtl', '.gbl') and not re.search(r'D0[13]\*', files[hit[0]]): bad.append(what + ' has nothing on it')
        elif ext == '.gm1':
            w, h = _outline(files[hit[0]])
            if abs(w - bw) > 0.05 or abs(h - bt) > 0.05: bad.append('outline is %.2f x %.2f mm, the board is %.2f x %.2f' % (w, h, bw, bt))
    drl = [n for n in files if n.lower().endswith(('.drl', '.xln'))]
    if not drl: bad.append('no drill file')
    for n in drl:
        if 'M30' not in files[n]: bad.append(n + ' is cut short (no M30)')
        holes += _holes_drill(files[n])
    if drl and holes != bh: bad.append('drill files have %d holes, the board has %d' % (holes, bh))
    if not bad: print('fab check: %d layers, %d holes and %.1f x %.1f mm all match the board' % (len(LAYERS), holes, bw, bt))
    return bad
