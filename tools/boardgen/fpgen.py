"""Footprints and simple 3D bodies from datasheet numbers.
two_row_tht(): parts with two rows of pins (displays, DIP-like modules). vrml_box(): a VRML body KiCad renders.
Write down in the notebook which numbers came from the datasheet and which were inferred."""
import os

def two_row_tht(path, name, pads, body, descr='', tags='', drill=1.0, pad=1.9, model=None, ref_y=None):
    """pads: {number: (x, y)} in mm, footprint origin at the body centre, y down. body: (w, h)."""
    W, H = body
    L = ['(footprint "%s"' % name, '\t(version 20260101)', '\t(generator "boardgen")', '\t(layer "F.Cu")',
         '\t(descr "%s")' % descr, '\t(tags "%s")' % tags]
    def prop(kind, val, y, layer, hide=False):
        h = '\n\t\t(hide yes)' if hide else ''
        return '\t(property "%s" "%s"\n\t\t(at 0 %s 0)\n\t\t(layer "%s")%s\n\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t)' % (kind, val, y, layer, h)
    L.append(prop('Reference', 'REF**', ref_y if ref_y is not None else -H / 2 - 1.5, 'F.SilkS'))
    L.append(prop('Value', name, H / 2 + 1.5, 'F.Fab'))
    L.append('\t(attr through_hole)')
    rect = lambda x0, y0, x1, y1, layer, w: '\t(fp_rect (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s"))' % (x0, y0, x1, y1, w, layer)
    L.append(rect(-W / 2, -H / 2, W / 2, H / 2, 'F.Fab', 0.1))
    L.append(rect(-W / 2 - 0.12, -H / 2 - 0.12, W / 2 + 0.12, H / 2 + 0.12, 'F.SilkS', 0.12))
    L.append(rect(-W / 2 - 0.5, -H / 2 - 0.5, W / 2 + 0.5, H / 2 + 0.5, 'F.CrtYd', 0.05))
    x1, y1 = pads['1']
    L.append('\t(fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))' % (x1 - 1.4, H / 2 + 0.6 if y1 > 0 else -H / 2 - 0.6, x1 + 1.4, H / 2 + 0.6 if y1 > 0 else -H / 2 - 0.6))
    L.append('\t(fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (effects (font (size 2 2) (thickness 0.3))))')
    for n, (x, y) in pads.items():
        L.append('\t(pad "%s" thru_hole %s (at %.2f %.2f) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))' % (n, 'rect' if n == '1' else 'circle', x, y, pad, pad, drill))
    if model:
        L.append('\t(model "%s"\n\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz 0 0 0))\n\t)' % model)
    L.append(')')
    open(path, 'w', newline='\n').write('\n'.join(L) + '\n')

def vrml_box(cx, cy, cz, sx, sy, sz, col, emis=(0, 0, 0)):
    """One box in KiCad VRML units (1 unit = 2.54 mm); x right, y toward the footprint top, z up. Inputs in mm."""
    U = 1 / 2.54
    return ('Transform { translation %.4f %.4f %.4f children Shape { appearance Appearance { material Material { '
            'diffuseColor %.3f %.3f %.3f emissiveColor %.3f %.3f %.3f specularColor 0.2 0.2 0.2 shininess 0.3 } } '
            'geometry Box { size %.4f %.4f %.4f } } }\n') % (cx * U, cy * U, cz * U, *col, *emis, sx * U, sy * U, sz * U)

def write_vrml(path, boxes, comment=''):
    open(path, 'w', newline='\n').write('#VRML V2.0 utf8\n# %s\n' % comment + ''.join(boxes))

def seven_segment_vrml(path, body, pads, standoff=0.3, seg_w=10.0, seg_h=11.0, bar=1.9, dx=-0.8, dp=True, comment=''):
    """Single-digit 7-segment display body: dark box, white segments, pins (pads as in two_row_tht)."""
    W, H, Z = body
    v = [vrml_box(0, 0, Z / 2 + standoff, W, H, Z, (0.18, 0.18, 0.19))]
    top = Z + standoff + 0.05; s, h = seg_w, seg_h
    for (x, y, a, b) in [(dx, h, s, bar), (dx, 0, s, bar), (dx, -h, s, bar), (dx + s / 2, h / 2, bar, h - 1),
                         (dx + s / 2, -h / 2, bar, h - 1), (dx - s / 2, h / 2, bar, h - 1), (dx - s / 2, -h / 2, bar, h - 1)]:
        v.append(vrml_box(x, y, top, a, b, 0.1, (0.93, 0.93, 0.90)))
    if dp: v.append(vrml_box(dx + s / 2 + 2.6, -h - 0.2, top, 1.8, 1.8, 0.1, (0.93, 0.93, 0.90)))
    for n, (x, y) in pads.items():
        v.append(vrml_box(x, -y, -1.35, 0.5, 0.5, 3.6, (0.8, 0.8, 0.82)))
    write_vrml(path, v, comment)
