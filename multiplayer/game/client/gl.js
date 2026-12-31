// Heliograph WebGL 2 adapter. Inputs are the renderer's packed mesh and
// mutable capture cache. No network code, clocks or game rules live here.
const W=640, H=360, planeBytes=W*H*4;
const MAP=0, COLUMN=1, SWATCH=2;
const geometryVertex=`#version 300 es
precision highp int;
precision highp float;
layout(location=0) in uvec4 xyBytes;
layout(location=1) in uvec4 zNormalBytes;
layout(location=2) in uint normalZ;
uniform ivec3 lens;       // native width, height and focal length
uniform ivec4 pose;       // translation and Q10 scale
uniform ivec4 basis;      // Q14 sine and cosine pairs for yaw, tilt
out highp vec3 screenUV;
flat out highp ivec2 swatchUV;
int s16(uint a,uint b){return int((a | b<<8u)<<16u)>>16;}
int s8(uint a){return int(a<<24u)>>24;}
ivec3 rotatePoint(ivec3 p){
    int x=(basis.y*p.x+basis.x*p.z)>>14;
    int z=(basis.y*p.z-basis.x*p.x)>>14;
    return ivec3(x,(basis.w*p.y-basis.z*z)>>14,(basis.w*z+basis.z*p.y)>>14);
}
void main(){
    ivec3 p=ivec3(s16(xyBytes.x,xyBytes.y),s16(xyBytes.z,xyBytes.w),s16(zNormalBytes.x,zNormalBytes.y));
    ivec3 n=ivec3(s8(zNormalBytes.z),s8(zNormalBytes.w),s8(normalZ));
    p=((rotatePoint(p)*pose.w)>>10)+pose.xyz;
    // Heliograph snaps to 1/16 of a logical pixel, truncating toward zero.
    // Keep ordinary homogeneous coordinates behind the near plane so GL
    // can clip crossing edges. The far plane is at infinity.
    float z=float(p.z);
    vec2 xy=vec2(p.xy)*float(lens.z)*2.0;
    if(p.z>=192)xy=trunc(xy*8.0/z)*(z*0.125);
    gl_Position=vec4(xy/vec2(lens.xy),z-384.0,z);
    // Compensate for GL's perspective interpolation. This engine samples
    // material captures with screen-linear, view-space normal coordinates.
    ivec2 uv=rotatePoint(n).xy+127;
    swatchUV=uv/2;
    screenUV=vec3(vec2(uv)*0.5*z,z);
}`;
const geometryFragment=`#version 300 es
precision highp float;
in highp vec3 screenUV;
flat in highp ivec2 swatchUV;
uniform bool swatch;
uniform highp sampler2D capture;
out vec4 colour;
void main(){
    ivec2 st=swatch?swatchUV:ivec2(floor(screenUV.xy/screenUV.z+0.0001));
    colour=vec4(texelFetch(capture,clamp(st,ivec2(0),ivec2(127)),0).bgr,1.);
}`;
const layersVertex=`#version 300 es
void main(){
    int v=gl_VertexID;
    gl_Position=vec4((v==1)?3.:-1.,(v==2)?3.:-1.,0.,1.);
}`;
const layersFragment=`#version 300 es
precision highp float;
uniform highp sampler2D world,background,hud;
uniform int divisor,skyScale;
out vec4 colour;
void main(){
    ivec2 xy=ivec2(gl_FragCoord.xy);
    ivec2 row=ivec2(xy.x,359-xy.y);
    vec4 fg=texelFetch(hud,row,0);
    vec4 object=texelFetch(world,xy/divisor,0);
    vec3 scene=object.a>0.5?object.rgb:texelFetch(background,row/skyScale,0).bgr;
    // Untouched overlay words have X=255, painted words have X=0.
    colour=vec4(fg.a>0.5?scene:fg.bgr,1.);
}`;

function program(gl,vs,fs){
    const p=gl.createProgram();
    for(const [type,source] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
        const s=gl.createShader(type);
        gl.shaderSource(s,source);gl.compileShader(s);
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(p,s);gl.deleteShader(s);
    }
    gl.linkProgram(p);
    if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
    return p;
}
function texture(gl,w,h){
    const t=gl.createTexture(),target=gl.TEXTURE_2D;
    gl.bindTexture(target,t);
    gl.texStorage2D(target,1,gl.RGBA8,w,h);
    gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
    gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
    gl.texParameteri(target,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
    gl.texParameteri(target,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    return t;
}
export class HeliographGL{
    constructor(canvas){
        canvas.width=W;canvas.height=H;
        const g=this.gl=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:false,stencil:false});
        if(!g)throw Error('Sunskip needs a WebGL 2 context.');
        this.highResolution=false;
        this.stats={};
        this.meshProgram=program(g,geometryVertex,geometryFragment);
        this.layerProgram=program(g,layersVertex,layersFragment);
        this.lens=g.getUniformLocation(this.meshProgram,'lens');
        this.swatch=g.getUniformLocation(this.meshProgram,'swatch');
        this.pose=g.getUniformLocation(this.meshProgram,'pose');
        this.basis=g.getUniformLocation(this.meshProgram,'basis');
        this.skyScale=g.getUniformLocation(this.layerProgram,'skyScale');
        this.divisor=g.getUniformLocation(this.layerProgram,'divisor');
        g.useProgram(this.meshProgram);g.uniform1i(g.getUniformLocation(this.meshProgram,'capture'),0);
        g.useProgram(this.layerProgram);
        for(const [i,name] of ['world','background','hud'].entries()){
            g.uniform1i(g.getUniformLocation(this.layerProgram,name),i);
        }
        this.material=texture(g,128,128);
        this.column=new Uint32Array(128);
        this.full=true;
        this.stripBytes=new Uint8Array(this.column.buffer);
        this.world=texture(g,W,H);
        this.background=texture(g,W,H);
        this.hud=texture(g,W,H);
        this.target=g.createFramebuffer();
        g.bindFramebuffer(g.FRAMEBUFFER,this.target);
        g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,this.world,0);
        this.depth=g.createRenderbuffer();
        g.bindRenderbuffer(g.RENDERBUFFER,this.depth);
        g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT24,W,H);
        g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,this.depth);
        if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('WebGL depth target unavailable');
        g.bindFramebuffer(g.FRAMEBUFFER,null);
        this.buffers=new Map();
        g.bindVertexArray(null);
        g.disable(g.DITHER);g.disable(g.BLEND);
    }
    begin(memory){
        const g=this.gl;
        this.bytes=new Uint8Array(memory.buffer);
        this.words=new DataView(memory.buffer);
        this.stats={width:0,height:0,draws:0,vertices:0,triangles:0,culled:0,uploads:0};
        g.bindFramebuffer(g.FRAMEBUFFER,this.target);
        g.clearColor(0,0,0,0);g.clearDepth(1);
        g.enable(g.DEPTH_TEST);g.depthFunc(g.LESS);
        g.enable(g.CULL_FACE);g.frontFace(g.CW);g.cullFace(g.BACK);
        g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
        g.useProgram(this.meshProgram);
        g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,this.material);
    }
    bindGeometry(m,v,t){
        const g=this.gl,b=this.bytes,size=v*9+t*6;
        // The WASM heap moves on collection. Raw addresses accelerate lookup,
        // but every byte is checked on hits to catch mutable and reused objects.
        let e=this.buffers.get(m);
        if(e){
            g.bindVertexArray(e.vao);
            const words=e.words;
            if(e.data.length===size&&e.v===v){
                let i=0;
                while(i<words.length&&words[i]===this.words.getUint32(m+12+i*4,true))i++;
                i*=4;
                while(i<size&&e.data[i]===b[m+12+i])i++;
                if(i===size)return e.mode;
            }
        }else{
            if(this.buffers.size>=128){
                for(const old of this.buffers.values()){
                    g.deleteBuffer(old.positions);g.deleteBuffer(old.indices);g.deleteVertexArray(old.vao);
                }
                this.buffers.clear();
            }
            e={};this.buffers.set(m,e);
            e.vao=g.createVertexArray();
            g.bindVertexArray(e.vao);
            e.positions=g.createBuffer();
            g.bindBuffer(g.ARRAY_BUFFER,e.positions);
            // Byte attributes preserve the unaligned nine-byte mesh records.
            for(let i=0;i<3;i++){
                g.enableVertexAttribArray(i);
                g.vertexAttribIPointer(i,i===2?1:4,g.UNSIGNED_BYTE,9,4*i);
            }
            e.indices=g.createBuffer();
            g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,e.indices);
        }
        e.v=v;
        e.data=b.slice(m+12,m+12+size);
        e.words=new Uint32Array(e.data.buffer,0,size>>2);
        g.bindBuffer(g.ARRAY_BUFFER,e.positions);
        g.bufferData(g.ARRAY_BUFFER,b,g.STATIC_DRAW,m+12,v*9);
        g.bufferData(g.ELEMENT_ARRAY_BUFFER,b,g.STATIC_DRAW,m+12+v*9,t*6);
        this.stats.uploads+=size;
        // Workshop swatches have vertical normals constant over each face.
        // Check that invariant on upload so arbitrary captures remain valid.
        e.mode=MAP;
        for(let i=6;i<v*9;i+=9)if(e.data[i]||e.data[i+2])return MAP;
        const index=m+12+9*v, y=k=>e.data[9*this.words.getUint16(k,true)+7];
        e.mode=SWATCH;
        for(let k=index;k<index+t*6;k+=6){
            if(y(k)!==y(k+2)||y(k)!==y(k+4)){e.mode=COLUMN;break}
        }
        return e.mode;
    }
    draw(framePtr,cachePtr,meshPtr,meshLen,tag=0){
        const g=this.gl,stats=this.stats,b=this.bytes;
        const c=new Int32Array(b.buffer,cachePtr,11);
        const v=this.words.getUint32(meshPtr,true),t=this.words.getUint32(meshPtr+4,true);
        const r=Math.ceil(c[6]*this.words.getUint32(meshPtr+8,true)/1024)+4;
        if(v===0||v>65536||meshLen!==12+9*v+6*t||meshPtr+meshLen>b.length)throw Error('Invalid Heliograph mesh');
        if(!stats.width){
            if(!((c[0]===320&&c[1]===180)||(c[0]===W&&c[1]===H)))throw Error('Unexpected Heliograph target');
            stats.width=this.highResolution?W:c[0];stats.height=this.highResolution?H:c[1];
            g.viewport(0,0,stats.width,stats.height);
        }
        const far=c[5]+r;
        if(far<192||(Math.abs(c[3])-r)*c[2]>(c[0]+1)*far/2||(Math.abs(c[4])-r)*c[2]>(c[1]+1)*far/2){
            stats.culled+=t;return 1;
        }
        if(!t)return 1;
        // A bird or a crystal can change at the same address between draws.
        // Consume geometry and material bytes while the import is active.
        g.uniform3i(this.lens,c[0],c[1],c[2]);
        g.uniform4i(this.pose,c[3],c[4],c[5],c[6]);
        g.uniform4i(this.basis,c[7],c[8],c[9],c[10]);
        const mode=this.bindGeometry(meshPtr,v,t);
        g.uniform1i(this.swatch,+(mode===SWATCH));
        // Y-only normals remain in capture column 63 under yaw and pitch.
        if(mode!==MAP){
            let changed=this.full;
            const capture=new Uint32Array(b.buffer,cachePtr+128,128*128);
            for(let y=0;y<128;y++){
                const value=capture[y*128+63];
                if(value!==this.column[y]){this.column[y]=value;changed=true}
            }
            if(changed){
                g.texSubImage2D(g.TEXTURE_2D,0,63,0,1,128,g.RGBA,g.UNSIGNED_BYTE,this.stripBytes);
                stats.uploads+=512;
            }
        }else{
            g.texSubImage2D(g.TEXTURE_2D,0,0,0,128,128,g.RGBA,g.UNSIGNED_BYTE,b,cachePtr+128);
            stats.uploads+=65536;
        }
        this.full=mode===MAP;
        g.drawElements(g.TRIANGLES,t*3,g.UNSIGNED_SHORT,0);
        if(tag)stats.actors=(stats.actors||0)|(1<<(tag-1));
        stats.draws++;stats.vertices+=v;stats.triangles+=t;
        return 1;
    }
    layer(unit,texture,ptr,scale,dirty){
        const g=this.gl,w=W/scale,rows=H/(scale*30);
        g.activeTexture(unit);g.bindTexture(g.TEXTURE_2D,texture);
        // Merge adjacent changed strips into a single texture update.
        for(let strip=0;strip<30;){
            if(!(dirty&(1<<strip))){strip++;continue}
            const first=strip;
            while(strip<30&&(dirty&(1<<strip)))strip++;
            const y=first*rows,h=(strip-first)*rows;
            g.texSubImage2D(g.TEXTURE_2D,0,0,y,w,h,g.RGBA,g.UNSIGNED_BYTE,this.bytes,ptr+y*w*4);
            this.stats.uploads+=w*h*4;
        }
    }
    end(backgroundPtr,overlayPtr,skyScale=1,skyMask=0x3fffffff,hudMask=0x3fffffff){
        const g=this.gl;
        g.bindVertexArray(null);g.bindFramebuffer(g.FRAMEBUFFER,null);
        g.disable(g.DEPTH_TEST);g.disable(g.CULL_FACE);
        g.viewport(0,0,W,H);g.useProgram(this.layerProgram);
        g.uniform1i(this.skyScale,skyScale);
        g.uniform1i(this.divisor,this.stats.width===320?2:1);
        g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,this.world);
        this.layer(g.TEXTURE1,this.background,backgroundPtr,skyScale,skyMask);
        this.layer(g.TEXTURE2,this.hud,overlayPtr,1,hudMask);
        g.drawArrays(g.TRIANGLES,0,3);
    }
    readPixels(){
        // Tests may call this synchronously after end(). It forces completion.
        const g=this.gl,a=new Uint8Array(planeBytes),out=new Uint8Array(planeBytes);
        g.readPixels(0,0,W,H,g.RGBA,g.UNSIGNED_BYTE,a);
        for(let i=0;i<H;i++)out.set(a.subarray(i*W*4,(i+1)*W*4),(H-i-1)*W*4);
        return out;
    }
}
