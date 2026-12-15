"""tools/catalog.json -> dist/catalog.json (без путей к исходникам)."""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
dist = os.path.join(here, '..', 'dist')
src = json.load(open(os.path.join(here, 'catalog.json')))
out = {'categories': src['categories'], 'contacts': src.get('contacts', []), 'products': []}
for p in src['products']:
    q = {k: p[k] for k in ('id', 'cat', 'name', 'price', 'note', 'photo') if k in p}
    if os.path.exists(os.path.join(dist, 'models', p['id'] + '.glb')):
        q['model'] = f"models/{p['id']}.glb"
    t = os.path.join(dist, 'img', 'thumbs', p['id'] + '.webp')
    if os.path.exists(t):
        q['thumb'] = f"img/thumbs/{p['id']}.webp"
    elif 'photo' in p:
        q['thumb'] = p['photo']
    out['products'].append(q)
json.dump(out, open(os.path.join(dist, 'catalog.json'), 'w'), ensure_ascii=False, indent=1)
print(len(out['products']), 'товаров,', sum('model' in p for p in out['products']), 'с 3D,', sum('thumb' in p for p in out['products']), 'с картинкой')
