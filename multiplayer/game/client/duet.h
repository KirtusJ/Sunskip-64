/* Presentation of two independently animated S3D1 actors.
 * Every reference in duo_peer is transient and cleared before collection. */
static H duo_list_copy(H from){
 H to=h_list(h_len(from));
 memcpy(ptr(to),ptr(from),sizeof(H)*h_len(from));
 return to;
}

// Hold just the partner's pose, dust and scalar data. snapshot_apply writes the
// local camera and common road into the same room before any draw. Rebase the
// partner's camera-relative yaw into world space first.
static H duo_capture(H source){
 H peer=duo_list_copy(source);
 h_set(peer,SK_M,duo_list_copy(h_get(source,SK_M)));
 H dust=duo_list_copy(h_get(source,SK_DUST));
 H data=h_get(dust,0);
 h_set(dust,0,h_str((const char*)ptr(data),h_len(data)));
 h_set(peer,SK_DUST,dust);
 h_set(peer,SK_YAW,h_get(source,SK_YAW)+h_get(h_get(source,SK_CAM),3));
 return peer;
}

static void duo_actors(H scene,H motion,H surface){
 duo_player=duo_seat;
 sk_actor(scene,motion,surface);
 if(duo_peer){
  H cam=h_get(scene,SK_CAM),m=h_get(duo_peer,SK_M);
  h_set(duo_peer,SK_YAW,h_get(duo_peer,SK_YAW)-h_get(cam,3));
  cm_trace(surface,h_get(duo_peer,SK_DUST),cam,m);
  duo_player=3-duo_seat;
  sk_actor(duo_peer,m,surface);
 }
 duo_player=0;
}

static void duo_chute_shadow(H s,H cam,H tiles,H m){
 H air=h_get(m,CH_AIR);
 if(air<0 || (ch_gap(h_get(m,CH_POS)/CH_STEP)&&h_get(m,CH_BRIDGE)!=2))return;
 H v=sk_at(cam,h_get(m,M_X),h_get(m,M_Y)-air+24,h_get(m,M_Z));
 h_set(v,3,h_get(m,CH_TURN)-h_get(cam,3));
 sk_lay(s,h_get(tiles,91),v,1024-air/2);
}

// sb_capture uses eleven eight-step ramps with a pitch-adjusted normal lookup.
// Recolour only the body, wings and belly. The eyes, contour, beak and toes
// keep the original colours. All bird faces sample column 63. Work in the
// transient draw cache so the shared base swatch remains unmodified.
static void duo_tint(H cache){
 static const uint32_t ramp[3][8]={
  {0x073875,0x005790,0x0079ac,0x009cbf,0x00cccd,0x25e8de,0x67fff0,0xc2fff3},
  {0x0a275b,0x113e76,0x00568e,0x0075a9,0x0093ba,0x00baca,0x00dfd5,0x57f0e8},
  {0x007887,0x0d9caa,0x4ebcbe,0x83e3dd,0xaef5df,0xc3ffef,0xe3fffa,0xf7fffa}
 };
 int cp=(int32_t)h_get4(cache,40);
 if(cp<=0)return;
 for(int y=0;y<128;y++){
  int n=(y*2-126)*16384/cp, j=(n+121)/22;
  if(j<0)j=0;
  if(j>=3)continue;
  int k=4+(n+110-j*22)*4/7;
  if(k<0)k=0;
  if(k>7)k=7;
  h_set4(cache,128+y*512+252,ramp[j][k]);
 }
}

static H duo_peer_colour(void){return duo_seat==1?SK_AQUA:SK_GOLD;}
static void duo_badge(H f,H x,H y,H ink){
 sk_oval(f,sk_xy(x,y),sk_wh(6,6),ink);
 sk_oval(f,sk_xy(x,y),sk_wh(5,5),SK_NAVY);
 hg_caption(f,hg_type(x-2,y-3,1),duo_seat==1?h_str("2",1):h_str("1",1),ink);
}

static void duo_map_pin(H f,H point){
 // The local star stays visible when both map positions coincide.
 H x=(point&4095)-1024,y=point>>12,ink=duo_peer_colour();
 H dir=y<121?1:-1;
 for(int i=3;i<=7;i++)sk_run(f,sk_xy(x,y+dir*i),1,ink);
 duo_badge(f,x,y+dir*13,ink);
}
static void duo_progress(H f,H d){
 // The kite points down. The teammate points up from below the course.
 H x=218+sk_max(0,sk_min(CH_LENGTH,d))*170/CH_LENGTH;
 for(int i=0;i<6;i++)sk_run(f,sk_xy(x-i,29+i),2*i+1,duo_peer_colour());
}
static void duo_radar(H f,H m,H c,H s){
 H peer=h_get(duo_peer,SK_M);
 H u=h_get(peer,M_X)-h_get(m,M_X),v=h_get(peer,M_Z)-h_get(m,M_Z);
 H scale=h_get(m,M_STAGE)==3?sk_reach(m):4250;
 // Keep the bearing legible even when the player is close enough to
 // overlap the pointer. At 1/16 pixel precision the dot is pinned between
 // the pointer and the rim. A ring around the pointer means coincidence.
 H x=(u*c-v*s)*16/scale,y=(u*s+v*c)*16/scale;
 H ink=duo_peer_colour();
 if(!x&&!y){
  sk_oval(f,sk_xy(574,295),sk_wh(7,7),ink);
  sk_oval(f,sk_xy(574,295),sk_wh(6,6),SK_NAVY);
  return;
 }
 H low=0,high=sk_max(x,-x)+sk_max(y,-y);
 while(low+1<high){
  H mid=(low+high)/2;
  if(mid*mid<x*x+y*y)low=mid;
  else high=mid;
 }
 H radius=sk_min(45,sk_max(15,high/16));
 x=574+x*radius/high;
 y=295-y*radius/high;
 duo_badge(f,x,y,ink);
}

static void duo_marker(H f,H scene,H local){
 if(h_get(local,M_MODE)!=1)return;
 H partner=h_get(duo_peer,SK_M);
 H v=sk_at(h_get(scene,SK_CAM),h_get(partner,M_X),h_get(partner,M_Y)+560,h_get(partner,M_Z));
 H z=h_get(v,2);
 if(z<450||z>25000)return;
 H x=320+h_get(v,0)*610/z, y=180-h_get(v,1)*610/z;
 if(x<15||x>625||y<66||y>333)return;
 H ink=duo_peer_colour();
 H label=duo_seat==1?h_str("P2",2):h_str("P1",2);
 sk_pad(f,sk_xy(x-11,y-18),sk_wh(23,13),SK_NAVY);
 hg_caption(f,hg_type(x-5,y-15,1),label,ink);
 for(int n=0;n<5;n++)sk_run(f,sk_xy(x-4+n,y-5+n),9-2*n,ink);
}
static void duo_label(H f,H m){
 if(h_get(m,M_MODE)!=1||h_get(m,M_STAGE)!=3)return;
 H label=duo_seat==1?h_str("P1  GOLD",8):h_str("P2  TEAL",8);
 sk_chip(f,sk_xy(12,299),68,19);
 hg_caption(f,hg_type(22,305,1),label,duo_seat==1?SK_GOLD:SK_AQUA);
}
static H duo_map_hint(void){
 static const char guide[]="P   RESUME    R   RETRY    X   SUN COURT";
 return h_str(guide,sizeof guide-1);
}
