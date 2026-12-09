# python3 tools/build_products.py: builds products.js from the scraped JSON (name, price, url, photo) plus this hand-checked table
# (size in the planner's terms, colours read off the photos, shape hints for the 3D view).
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

src = {}
for f in ['ikea.jsonl', 'jysk.jsonl', 'bazos_pick.jsonl', 'extra.jsonl']:
    for l in open(os.path.join(HERE, 'data', f)):
        r = json.loads(l); src[r['n']] = r

# n: (w, d, h, color, color2, look, short name, note)   w = along the front, d = front to back
P = {
  # only the pieces on the shopping list (nabytek.md). look drives the 3D model.
  307: (80, 48, 107, '#CAAF87', None, dict(drawers=4, grip='top'), 'ANKARUDDEN, dub', ''),
  306: (98, 57, 190, '#C5AA8C', None, dict(doors=2, drawers=2, stack=1, under=1, knobs=1), 'VILHATTEN, dub + 2× HAMPHULT', 'Price includes two packs of HAMPHULT oak knobs (2 × 149 Kč). Two drawers under the right door.'),
  18: (147, 39, 147, '#D2C2AC', None, None, 'KALLAX 4×4, bíle mořený dub', ''),
  110: (72, 80, 98, '#5E6448', '#C9A06D', dict(kind='wing', cord=1), 'HUNDESTED, zelený manšestr', ''),
  311: (66, 68, 84, '#6C6C6C', '#C9A06D', dict(kind='shell'), 'UDSBJERG, šedá/dub', ''),
  312: (80, 55, 43, '#C9A57A', None, dict(legs='nest'), 'MUNKEBO, Ø55 + Ø45', 'Two tables, 43 and 40 cm high. The small one slides under the big one.'),
  330: (55, 55, 45, '#D2C2AC', None, dict(shape='rect', legs='thick', tt=5), 'LACK, bíle mořený dub', ''),
  323: (160, 80, 75, '#B88A5A', '#26282B', dict(build='desk_trestle', top='lamella'), 'Dubová deska + 2× DECO', 'Hornbach oiled oak top 160 × 80 × 2.6 cm on two Bauhaus DECO black lacquered pine trestles (559 Kč each, 70 × 41 × 72 cm, fixed height): bauhaus.cz/deco-univerzalni-koza-26708814'),
  # rugs (the planner turns them to match the rug they replace). pile: flat | short | shag
  313: (120, 180, 1, '#CFC4B6', '#2B2A28', dict(pile='flat', stripes=1), 'TIPHEDE, přírodní/černá', ''),
  314: (160, 230, 1, '#4A5444', None, dict(pile='flat'), 'MORUM, tm. zelená', 'Indoor/outdoor flat weave.'),
  315: (160, 230, 1, '#B3A495', None, dict(pile='flat'), 'MORUM, béžová', 'Indoor/outdoor flat weave.'),
  316: (120, 180, 3, '#E2DACF', None, dict(pile='shag'), 'ÄRENDE, krémová', ''),
  317: (80, 150, 3, '#62665F', None, dict(pile='shag'), 'LINDKNUD, tmavě šedá', ''),
  324: (120, 170, 2, '#4C5A45', None, dict(pile='short'), 'POUFFY 5100, tm. zelená', ''),
  325: (80, 150, 3, '#7E9A4C', None, dict(pile='shag'), 'Life, zelená (Ayyildiz)', ''),
  # lamps already owned. look: shade = drum | cyl | globe | dome | cone, sw/sh = shade width/height, base = tripod | feet | vase | arm, weave = cane; color2 = pole
  326: (29, 29, 153, '#F2F0EA', '#D4D5D5', dict(shade='cyl', sw=42, sh=27), 'RINGSTA / SKAFTET, bílá/nikl', ''),
  327: (18, 12, 47, '#F6EEDD', '#1E1F21', dict(base='arm', sw=12.5, wood='#D9B98F'), 'TVÄRHAND, černá/bambus', 'Bare globe bulb on a black arm, bamboo base.'),
  328: (18, 18, 30, '#ECEAE4', '#D8B98F', dict(base='tripod', shade='cyl', sh=16), 'STORSEGEL, jasan/bílá', ''),
  329: (13, 13, 26, '#D9B27C', '#1E1F21', dict(base='feet', shade='cyl', sh=23, weave='cane'), 'SAXHYTTAN, béžová/černá', 'Cane cylinder shade on small black feet.'),
  # window curtains: keep the planner's curtain size
  310: (None, None, None, '#7E816D', None, dict(weave='linen'), 'DYTÅG, šedozelené', 'Linen, filters light. 145 × 300 cm per curtain, hem to fit.'),
  318: (None, None, None, '#A3A797', None, dict(weave='cotton'), 'LENDA, světle šedozelená', '140 × 250 cm per curtain.'),
  # bedding: color = background, color2 = print
  319: (None, None, None, '#4E4A36', '#C98E8A', dict(pattern='floral'), 'KÄRRDUNÖRT, tm. zelená/barevné', ''),
  320: (None, None, None, '#3D433A', '#E6E3D8', dict(pattern='lace'), 'DAGGBJÖRNBÄR, tm. zelená', ''),
  321: (None, None, None, '#D3DAD0', '#6F8A6E', dict(pattern='paisley'), 'RODGERSIA, zelená/bílá', ''),
}
CAT = {'bed', 'nightstand', 'dresser', 'wardrobe', 'wardrobe_top', 'kallax', 'armchair', 'coffee', 'office', 'chair', 'lamp', 'table_lamp', 'plant', 'desk', 'shelf', 'bedbench', 'wallshelf', 'rug', 'screen', 'slats', 'curtain_div', 'curtains', 'bedding'}
ADDONS = {306: 2 * 149}  # VILHATTEN comes with the HAMPHULT knobs
SHOPS = {'ikea.com': 'IKEA', 'jysk.cz': 'JYSK', 'hornbach.cz': 'Hornbach', 'breno.cz': 'Breno', 'bonami.cz': 'Bonami', 'brwcz.cz': 'BRW'}
SHOP = lambda u: next((v for k, v in SHOPS.items() if k in u), 'Bazoš')
out = {}
for n, (w, d, h, c, c2, look, name, note) in P.items():
    r = src[n]; cat = r['cat']; assert cat in CAT, cat
    shop = SHOP(r['url'])
    img = r['img']  # small versions: the picker shows 44 px thumbnails
    if shop == 'IKEA': img += '?f=xxs'
    if shop == 'JYSK': img = img.replace('wd3.large', 'wd3.small')
    p = {'id': f'{shop.lower().replace("š", "s")}-{n}', 'shop': shop, 'name': name, 'price': round(r['price'] + ADDONS.get(n, 0)) if r.get('price') else None,
         'url': r['url'], 'img': img}
    for k, v in (('w', w), ('d', d), ('h', h)):
        if v is not None: p[k] = v
    p['color'] = c
    if c2: p['color2'] = c2
    if look: p['look'] = look
    if shop == 'Bazoš': note = (f"{r['loc'].strip()}. " + note).strip()
    if note: p['note'] = note
    p['checked'] = r.get('checked', '2026-09-29')
    out.setdefault(cat, []).append(p)
order = list(SHOPS.values()) + ['Bazoš']
for k in out: out[k].sort(key=lambda p: order.index(p['shop']))
js = '// Real products for the planner, one list per kind of piece. Generated by tools/build_products.py from the shopping list (nabytek.md); each product has its check date.\n'
js += '// w = along the front, d = front to back, h = height (cm). color/color2/look drive the 3D model. Missing w/d/h keep the size of the piece it replaces.\n'
js += 'window.PRODUCTS = {\n' + ''.join(f'  {k}: [\n' + ''.join('    ' + json.dumps(p, ensure_ascii=False) + ',\n' for p in v) + '  ],\n' for k, v in out.items()) + '};\n'
open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'products.js'), 'w').write(js)
print({k: len(v) for k, v in out.items()}, sum(map(len, out.values())))
