static H displayed_mo_falls, displayed_mo_total;
// Only the mesh submit import crosses from WASM to the GL host.
// Original geometry is baked in object space, independently of frame rate.
static H snapshot_empty_motion(void);
__attribute__((import_module("heliograph"),import_name("mesh")))
extern void submit_mesh(U*,U*,U*,int,int);
// Role is nonzero only while the player mesh is being submitted.
static int duo_tag,duo_seat,duo_player;
static H duo_peer;
static void duo_actors(H,H,H);
static void duo_chute_shadow(H,H,H,H);
static void duo_radar(H,H,H,H);
static void duo_marker(H,H,H);
static void duo_label(H,H);
static H duo_map_hint(void);
static void duo_map_pin(H,H);
static void duo_progress(H,H);
static void duo_tint(H);
static H h_helio_validate(H m){
 if(h_len(m)<12)return 0;
 H n=h_get4(m,0),t=h_get4(m,4),r=h_get4(m,8);
 if(n<1||n>65536||r<1||r>32767||h_len(m)!=12+n*9+t*6)return 0;
 for(int i=0;i<n;i++){
  H x=(int16_t)h_get2(m,12+i*9),y=(int16_t)h_get2(m,14+i*9),z=(int16_t)h_get2(m,16+i*9);
  if(x*x+y*y+z*z>r*r)return 0;
 }
 for(int i=0;i<3*t;i++)if(h_get2(m,12+n*9+i*2)>=n)return 0;
 return 1;
}
static H h_helio_draw(H frame,H cache,H mesh){
 if(duo_tag==2)duo_tint(cache);
 submit_mesh(ptr(frame),ptr(cache),ptr(mesh),h_len(mesh),duo_tag);
 return 1;
}
// The world and sky can use different sample grids. The compositor
// expands a low-resolution sky even when drawing high-resolution geometry.
static U *small_sky;
static H h_helio_twice(H out,H f,H spec){
 CHECK(h_len(out)>=921600&&h_len(f)>=230400);
 small_sky=ptr(f);
 return 1;
}
