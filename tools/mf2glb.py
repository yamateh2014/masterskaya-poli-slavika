"""3MF (Bambu/Orca/Prusa/Anycubic) -> GLB с цветами для витрины.
python mf2glb.py in.3mf out.glb [--plate N] [--faces 150000]"""
import sys, re, zipfile, argparse, json
import xml.etree.ElementTree as ET
import numpy as np, trimesh

NS = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
PNS = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
MNS = '{http://schemas.microsoft.com/3dmanufacturing/material/2015/02}'

def mat(s):
    v = [float(x) for x in s.split()]
    m = np.eye(4); m[:3, :3] = np.array(v[:9]).reshape(3, 3).T; m[:3, 3] = v[9:12]
    return m

def paint_state(code):
    """Декодирует paint_color (TriangleSelector): берём первое ненулевое состояние листа."""
    if not code: return 0
    bits = []
    for ch in reversed(code):
        n = int(ch, 16)
        bits += [(n >> i) & 1 for i in range(4)]
    i = 0
    def rd(k):
        nonlocal i
        v = 0
        for j in range(k): v |= bits[i + j] << j
        i += k; return v
    def node():
        split = rd(2)
        if split:
            rd(2)  # special side
            states = [node() for _ in range(split + 1)]
            nz = [s for s in states if s]
            return max(set(nz), key=nz.count) if nz else 0
        st = rd(2)
        if st == 3: st = rd(4) + 3
        return st
    try: return node()
    except IndexError: return 0

class Pkg:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.names = set(self.z.namelist())
        self.cache = {}
        self.colors = ['#d9d4cc']
        self.obj_ext = {}; self.part_ext = {}; self.plates = {}
        try:
            ps = json.loads(self.z.read('Metadata/project_settings.config'))
            self.colors = ps.get('filament_colour') or self.colors
        except Exception: pass
        try:
            ms = ET.fromstring(self.z.read('Metadata/model_settings.config'))
            for o in ms.iter('object'):
                for md in o.findall('metadata'):
                    if md.get('key') == 'extruder': self.obj_ext[o.get('id')] = int(md.get('value'))
                for p in o.findall('part'):
                    for md in p.findall('metadata'):
                        if md.get('key') == 'extruder': self.part_ext[(o.get('id'), p.get('id'))] = int(md.get('value'))
            for pl in ms.iter('plate'):
                pid = None; objs = []
                for md in pl.findall('metadata'):
                    if md.get('key') == 'plater_id': pid = int(md.get('value'))
                for mi in pl.findall('model_instance'):
                    d = {m.get('key'): m.get('value') for m in mi.findall('metadata')}
                    objs.append((d.get('object_id'), int(d.get('instance_id', 0))))
                if pid: self.plates[pid] = objs
        except Exception: pass

    def doc(self, name):
        name = name.lstrip('/')
        if name not in self.cache:
            root = ET.fromstring(self.z.read(name))
            res = {}
            colgroups = {}
            for el in root.iter():
                if el.tag in (NS + 'basematerials',):
                    colgroups[el.get('id')] = [b.get('displaycolor') for b in el]
                elif el.tag == MNS + 'colorgroup':
                    colgroups[el.get('id')] = [c.get('color') for c in el]
            for o in root.find(NS + 'resources').findall(NS + 'object'):
                res[o.get('id')] = o
            self.cache[name] = (root, res, colgroups)
        return self.cache[name]

    def color_of(self, ext):
        ext = max(1, ext)
        return self.colors[(ext - 1) % len(self.colors)]

    def collect(self, docname, oid, M, ext, out, top_id, part_id=None):
        root, res, cg = self.doc(docname)
        o = res[oid]
        mesh = o.find(NS + 'mesh')
        if mesh is not None:
            vs = np.array([[float(v.get('x')), float(v.get('y')), float(v.get('z'))]
                           for v in mesh.find(NS + 'vertices')], dtype=np.float64)
            tri_el = mesh.find(NS + 'triangles')
            tris = []; cols = []
            e_part = self.part_ext.get((top_id, part_id), ext)
            opid = o.get('pid'); opi = o.get('pindex')
            for t in tri_el:
                tris.append((int(t.get('v1')), int(t.get('v2')), int(t.get('v3'))))
                pc = t.get('paint_color') or t.get('mmu_segmentation') or t.get('slic3rpe:mmu_segmentation')
                c = None
                if pc:
                    st = paint_state(pc)
                    if st: c = self.color_of(st)
                if c is None:
                    pid = t.get('pid') or opid; p1 = t.get('p1') or opi
                    if pid in cg and p1 is not None:
                        c = cg[pid][int(p1)][:7]
                cols.append(c or self.color_of(e_part))
            if tris:
                v = np.c_[vs, np.ones(len(vs))] @ M.T
                out.append((v[:, :3], np.array(tris), cols))
            return
        comps = o.find(NS + 'components')
        if comps is None: return
        for c in comps:
            path = c.get(PNS + 'path') or docname
            m = mat(c.get('transform')) if c.get('transform') else np.eye(4)
            self.collect(path, c.get('objectid'), M @ m, ext, out, top_id, c.get('objectid'))

def convert(sources, dst, faces=150000, gap=8.0):
    """sources: [(path, {plates} | None), ...]"""
    groups_pl = []   # [(pk, items)]
    for src, plates in sources:
        pk = Pkg(src)
        root, res, _ = pk.doc('3D/3dmodel.model')
        items = {}
        for it in root.find(NS + 'build').findall(NS + 'item'):
            if it.get('printable') == '0': continue
            items.setdefault(it.get('objectid'), []).append(it)
        if pk.plates:
            for pid in sorted(pk.plates):
                if plates and pid not in plates: continue
                its, seen = [], {}
                for oid, inst in pk.plates[pid]:
                    lst = items.get(oid, [])
                    k = seen.get(oid, 0); seen[oid] = k + 1
                    if k < len(lst): its.append(lst[k])
                groups_pl.append((pk, its))
        else:
            groups_pl.append((pk, [i for l in items.values() for i in l]))
    parts = []
    for gi, (pk, its) in enumerate(groups_pl):
        for it in its:
            oid = it.get('objectid')
            M = mat(it.get('transform')) if it.get('transform') else np.eye(4)
            out = []
            pk.collect('3D/3dmodel.model', oid, M, pk.obj_ext.get(oid, 1), out, oid)
            for v, t, c in out:
                parts.append((gi, v, t, c))
    # упаковка столов: каждый стол сжимаем в свою рамку и ставим в ряды
    boxes = []
    for gi in range(len(groups_pl)):
        vs = [p[1] for p in parts if p[0] == gi]
        if not vs: boxes.append(None); continue
        V = np.vstack(vs); boxes.append((V.min(0), V.max(0)))
    valid = [b for b in boxes if b is not None]
    area = sum((b[1][0]-b[0][0]) * (b[1][1]-b[0][1]) for b in valid)
    row_w = max(max(b[1][0]-b[0][0] for b in valid), (area ** 0.5) * 1.25)
    x = y = 0.0; rowh = 0.0; offs = {}
    for gi, b in enumerate(boxes):
        if b is None: continue
        w, h = b[1][0]-b[0][0], b[1][1]-b[0][1]
        if x > 0 and x + w > row_w:
            x = 0.0; y -= rowh + gap; rowh = 0.0
        offs[gi] = np.array([x - b[0][0], y - b[1][1], -b[0][2]])
        x += w + gap; rowh = max(rowh, h)
    out = [(v + offs[gi], t, c) for gi, v, t, c in parts]
    groups = {}
    for v, t, cols in out:
        cols = np.array(cols)
        for c in np.unique(cols):
            sel = t[cols == c]
            groups.setdefault(c.lower(), []).append(trimesh.Trimesh(v, sel, process=False))
    total = sum(sum(len(m.faces) for m in ms) for ms in groups.values())
    ratio = min(1.0, faces / max(total, 1))
    scene = trimesh.Scene()
    allv = []
    meshes = []
    for c, ms in groups.items():
        m = trimesh.util.concatenate(ms)
        m.merge_vertices()
        m.remove_unreferenced_vertices()
        if ratio < 0.98 and len(m.faces) > 2000:
            try:
                import fast_simplification
                pts, fc = fast_simplification.simplify(m.vertices.astype(np.float32), m.faces.astype(np.int32), target_reduction=1 - ratio)
                m = trimesh.Trimesh(pts, fc, process=True)
            except Exception as e:
                print('simplify fail', e)
        rgb = trimesh.visual.color.hex_to_rgba(c[:7])
        rgb[3] = 255
        m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            baseColorFactor=rgb, roughnessFactor=0.75, metallicFactor=0.0, name=c))
        meshes.append(m); allv.append(m.vertices)
    V = np.vstack(allv)
    lo, hi = V.min(0), V.max(0)
    shift = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    R = trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])
    for m in meshes:
        m.apply_translation(shift); m.apply_transform(R)
        scene.add_geometry(m)
    scene.export(dst)
    size = hi - lo
    print(f'{dst}: {total} -> {sum(len(m.faces) for m in meshes)} граней, {len(groups_pl)} стол(ов), цвета {list(groups)}, размер {size.round(1)} мм')
    return size

if __name__ == '__main__':
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    cat = json.load(open(os.path.join(here, 'catalog.json')))
    outdir = os.path.join(here, '..', 'dist', 'models')
    os.makedirs(outdir, exist_ok=True)
    only = set(sys.argv[1:])
    for p in cat['products']:
        if only and p['id'] not in only: continue
        if 'sources' not in p: continue
        srcs = [(os.path.expanduser(s[0]), set(s[1]) if len(s) > 1 and s[1] else None) for s in p['sources']]
        try:
            convert(srcs, os.path.join(outdir, p['id'] + '.glb'), p.get('faces', 70000))
        except Exception as e:
            import traceback; traceback.print_exc(); print('FAIL', p['id'])
