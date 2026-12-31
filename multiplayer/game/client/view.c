#define SPACE (24*1024*1024)
#define CLIENT_VIEW
#include "../engine/runtime.h"
#define SNAPSHOT_CLIENT
#include "../server/snapshot.h"
#include "duet.h"
static U assets[791400],wire[8192];
static int previous_scale[2];
API(pack) U *pack(void){return assets;}
API(wire) U *packet(void){return wire;}
API(init) void init(void){
 fault=side=used=collections=0;
 previous_scale[0]=previous_scale[1]=0;
 h_literals();
 root=sk_new(h_str((char*)assets,sizeof assets));
}
API(background) U *background(void){return small_sky?small_sky:ptr(h_get(root,SK_FULL));}
API(skyScale) int sky_scale(void){return small_sky?2:1;}
API(usage) unsigned usage(void){return used;}
API(cycles) unsigned cycles(void){return collections;}
static U *present(int len,int checkpoint,int peer_len,int role){
 duo_peer=0;duo_seat=role;
 if(len<32||len>SNAP_MAX)return 0;
 if(peer_len&&(peer_len<32||peer_len>SNAP_MAX||wire[4096+4]!=wire[4]||wire[4096+5]!=wire[5]||
               snap_u32(wire+4096+12)!=snap_u32(wire+12)))return 0;
 // Make room for transient mesh and panorama construction on first entry.
 if(wire[5]<5 && h_kind(h_get(h_get(root,SK_ROOMS),wire[5]))!=3)
    collect_from(SPACE/2);
 else collect();
 if(peer_len){
  if(!snapshot_apply(root,wire+4096,peer_len))return 0;
  duo_peer=duo_capture(root);
 }
 if(!snapshot_apply(root,wire,len)){duo_peer=0;return 0;}
 displayed_mo_total=wire[6];displayed_mo_falls=snap_u32(wire+8);
 h_set(root,SK_SAVE,checkpoint!=0);
 // sk_paint touches a pitch-dependent subset. Reset the sampling column
 // so omitted rows cannot retain a colour from a previously rendered pose.
 U *cache=ptr(h_get(h_get(root,SK_SCENE),9));
 for(int i=0;i<128;i++)memset(cache+128+252+512*i,0,4);
 small_sky=NULL;
 U *overlay=ptr(sk_frame(root));
 duo_peer=0;
 return overlay;
}
API(render) U *view_snapshot(int len,int checkpoint){
 return present(len,checkpoint,0,0);
}
API(renderDuo) U *view_duo(int len,int peer_len,int seat){
 if(seat<0||seat>1)return 0;
 return present(len,0,peer_len,seat+1);
}

// Compare against the previous texture contents in 30 horizontal strips.
// A skipped snapshot or a change in sky resolution cannot leave stale pixels.
API(dirty) unsigned dirty(int sky){
 static uint64_t old[2][640*360/2];
 CHECK(sky==0 || sky==1);
 int scale=sky?sky_scale():1;
 int words=640*360/(2*30*scale*scale);
 uint64_t *src=(uint64_t*)(sky?background():ptr(h_get(root,SK_FOCUS)));
 uint64_t *dst=old[sky];
 unsigned mask=0;
 for(int strip=0;strip<30;strip++,src+=words,dst+=words){
  int i=0;
  if(previous_scale[sky]==scale)while(i<words&&src[i]==dst[i])i++;
  if(i<words){
   mask|=1u<<strip;
   memcpy(dst,src,words*8);
  }
 }
 previous_scale[sky]=scale;
 return mask;
}
