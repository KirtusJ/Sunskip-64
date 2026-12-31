"""Generate a view-only Humboldt header from the pinned Palace program."""
from pathlib import Path
import re, json
here=Path(__file__).resolve().parent
src=(here.parent/'engine/humboldt/game.h').read_text()
pre=src[:re.search(r'^H \w+\([^\n]*\);',src,re.M).start()]
functions={m[1]:m[0] for m in re.finditer(r'^H (\w+)\([^\n]*\) \{\n[\s\S]*?^\}',src,re.M)}
def replace(name,a,b):
    assert functions[name].count(a)==1,(name,a)
    functions[name]=functions[name].replace(a,b)
replace('sk_new','mo_new()','snapshot_empty_motion()')
replace('sk_new','  sk_level(v_a);','')
replace('sk_new','h_bytes((HG_PIXELS * 2LL))','h_bytes(HG_PIXELS)')
# A disk-based software framebuffer cache cannot preserve depth across GL draws.
# Always emit geometry. Reuse its old cache allocation as the transparent HUD.
for name in ('sk_court','sk_fast'):
    replace(name,'if ((h_eq(v_key,h_get(v_a,SK_CACHE))))','if (0)')
    functions[name]=re.sub(r'^ *h_paste\(h_get\(v_a,SK_FOCUS\),0LL,.*?;\n','',functions[name],flags=re.M)
replace('sk_finish_screen','  sk_weather(','''  v_f = h_get(v_a,SK_FOCUS);
  uint32_t *overlay=(uint32_t*)ptr(v_f);
  for(int j=0;j<640*360;j++)overlay[j]=0xff000000u;
  sk_weather(''')
# Software lab gallery, probe and depth buffers are unused in the GL path.
# Retain the validated assets, sine table and material capture.
f=functions['hg_open']
functions['hg_open']=f[:f.index('  v_plate = h_bytes(')]+"""  h_set(v_s,9LL,h_bytes(128LL+65536LL));
  h_set(v_s,10LL,h_bytes(HG_PIXELS));
"""+f[f.index('  return v_s;'):]
replace('sk_new','h_bytes(460800LL)','h_bytes(230400LL)')
replace('sk_new','  h_set(v_a,SK_GLASS,h_bytes(230400LL));','')
replace('sk_fast','    h_paste(v_f,230400LL,h_get(v_a,SK_GLASS));','')
replace('sk_court','    h_paste(h_get(v_s,10LL),HG_PIXELS,h_get(v_s,11LL));','')
replace('sk_frame','    h_paste(v_f,HG_PIXELS,h_get(v_s,11LL));','')
# The server already sent the final displayed counters.
for n in ('mo_falls','mo_total'):
    functions[n]=functions[n].split('{')[0]+'{ return displayed_'+n+';\n}'
# Full sky panoramas are used only on the court title. Every other
# scene runs sk_horizon on the packed 320-wide sky bank.
replace('sk_sky','  h_set(v_q,0LL,v_f);','  if (v_stage==3) h_set(v_q,0LL,v_f);')
replace('sk_sky','  h_set(v_q,1LL,h_join(1,(H[]){v_f}));',
                 '  if (v_stage==3) h_set(v_q,1LL,h_join(1,(H[]){v_f}));')
replace('sk_sky','v_far = h_join(1,(H[]){v_f});','v_far = v_stage==3?h_join(1,(H[]){v_f}):v_f;')

# Two co-present actors share one camera, depth target and sky per viewer.
# Keep injections local to the presentation build. The original game and its
# authoritative simulation do not know about the WebGL host.
for n in ('sk_frame','sk_fast'):
    replace(n,'sk_actor(v_a,v_m,v_s);','duo_actors(v_a,v_m,v_s);')
for n in ('sk_court','sk_fast','sk_isles'):
    replace(n,'sk_shadow(v_a,v_m,v_s);','''sk_shadow(v_a,v_m,v_s);
    if (duo_peer) sk_shadow(duo_peer,h_get(duo_peer,SK_M),v_s);''')
# The chute places its shadow on the sled track rather than a platform.
replace('ch_draw','  ch_lights(v_s,v_c,v_tiles,v_m);','''  ch_lights(v_s,v_c,v_tiles,v_m);
  if(duo_peer)duo_chute_shadow(v_s,v_c,v_tiles,h_get(duo_peer,SK_M));''')
# Mark just the primary bird. Companion effects and stage crystals retain
# their original palette even when the cyan bird is in the scene.
replace('sk_actor','  bird_draw(v_s,h_get(v_a,SK_BIRD),v_pose,v_v);\n  if', '''  duo_tag=duo_player;
  bird_draw(v_s,h_get(v_a,SK_BIRD),v_pose,v_v);
  duo_tag=0;
  if''')
replace('sk_radar','  sk_pointer(v_f);','''  if (duo_peer) duo_radar(v_f,v_m,v_c,v_s);
  sk_pointer(v_f);''')
# Include the peer in atlas bounds even when outside the course (a fall).
replace('map_show','v_pts = h_list((v_n + 1LL));',
        'v_pts = h_list(v_n + 1LL + (duo_peer!=0));')
replace('map_show','  v_b = map_bounds(v_pts);','''  if(duo_peer){
    H peer=h_get(duo_peer,SK_M);
    H pos=sk_point(h_get(peer,M_X),h_get(peer,M_Y),h_get(peer,M_Z));
    h_set(v_pts,v_n+1,map_coord(pos,v_a,v_k));
  }
  v_b = map_bounds(v_pts);''')
replace('map_show','  v_tag = h_lit[187];','''  if(duo_peer)duo_map_pin(v_f,map_loc(h_get(v_pts,v_n+1),v_b));
  v_tag = h_lit[187];''')
replace('ch_strip_hud','  return 0;', '''  if(duo_peer)duo_progress(v_f,h_get(h_get(duo_peer,SK_M),CH_POS));
  return 0;''')
replace('sk_finish_screen','  sk_ui(v_f,v_m,', '''  if(duo_peer)duo_marker(v_f,v_a,v_m);
  sk_ui(v_f,v_m,''')
replace('sk_finish_screen','  sk_notice(v_f,', '''  if(duo_seat)duo_label(v_f,v_m);
  else sk_notice(v_f,''')
replace('sk_atlas','sk_wh(284LL,1LL),h_lit[203],SK_GOLD','sk_wh(284LL,1LL),duo_seat?duo_map_hint():h_lit[203],SK_GOLD')

# duo_actors calls sk_actor from the C bridge, outside the reachability pass.
required={'sk_actor','sk_new','sk_frame','_course','sk_sky','sk_world_ink','ch_make','sk_island'}
while True:
    more=required|{n for f in required for n in re.findall(r'\b(\w+)\(',functions[f]) if n in functions}
    if more==required:break
    required=more
blocked={'mo_new','_begin_course','mo_step','sk_step','sk_follow','sk_level','sk_prism','ps_tick','cm_tick','ks_open','ks_pack'}
assert not required&blocked,required&blocked
out=[pre]+[f.split(' {')[0]+';' for n,f in functions.items() if n in required]+[f for n,f in functions.items() if n in required]
(here/'view-game.h').write_text('\n'.join(out)+'\n')
(here/'functions.json').write_text(json.dumps(dict(included=sorted(required),excluded=sorted(set(functions)-required)),indent=2)+'\n')
print('Client view',len(required),'of',len(functions),'Humboldt functions')
