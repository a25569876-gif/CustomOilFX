"""離線 OpenGL 網格預覽，不接觸遊戲程序。"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

import moderngl as gl


class Renderer:
    def __init__(self):
        self.ctx = gl.create_standalone_context()
        self.program = self.ctx.program(vertex_shader="""#version 330
            in vec3 pos, normal;
            in vec2 uv;
            uniform vec3 center;
            uniform vec2 scale;
            uniform float angle;
            out vec3 N;
            out vec2 T;
            void main(){
                float c=cos(angle), s=sin(angle);
                mat3 R=mat3(c,0,-s, s,0,c, 0,1,0);
                vec3 v=R*(pos-center);
                gl_Position=vec4(v.xy*scale,-v.z*.45,1);
                N=R*normal;
                T=uv;
            }""",fragment_shader="""#version 330
            in vec3 N;
            in vec2 T;
            uniform sampler2D albedo;
            uniform vec4 gloss;
            uniform float amount;
            uniform bool textured, selected, flipped;
            out vec4 color;
            void main(){
                vec3 n=normalize(N+vec3(0,0,.00001));
                if(n.z<0.) n=-n;
                vec3 base=vec3(.56,.67,.74);
                if(textured) base=texture(albedo,vec2(T.x,flipped?1.-T.y:T.y)).rgb;
                if(selected && !textured) base=vec3(.18,.85,.81);
                float key=max(0.,dot(n,normalize(vec3(-.55,.78,.65))));
                float rim=pow(1.-abs(n.z),3.);
                vec3 rgb=base*(.53+.59*key)+vec3(.07,.12,.15)*rim;
                if(selected && amount>0.){
                    float h=max(0.,dot(n,normalize(vec3(-.38,.32,.87))));
                    float shine=pow(h,6.+90.*gloss.y)+rim*gloss.w;
                    rgb*=1.-min(1.,amount*gloss.z);
                    rgb+=(1.-rgb)*clamp(amount*gloss.x*shine*3.,0.,1.);
                }
                if(selected) rgb+=vec3(.01,.17,.15)*rim;
                color=vec4(rgb,1);
            }""")
        self.resources=[]
        self.frame=None
        self.tex=None
        self.key=None

    def load(self, key, positions, indices, uv):
        if self.key==key:
            return
        for obj in reversed(self.resources):
            obj.release()
        self.resources=[]
        self.key=None
        if len(indices)%3 or indices.max()>=len(positions):
            raise ValueError("模型索引超出範圍")
        tri=indices.reshape(-1,3)
        a,b,c=positions[tri].transpose(1,0,2)
        normals=np.zeros_like(positions)
        faces=np.cross(b-a,c-a)
        for ids in tri.T:
            np.add.at(normals,ids,faces)
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
        vertices=np.column_stack((positions,normals,uv)).astype("f4")
        vb=self.ctx.buffer(vertices.tobytes())
        ib=self.ctx.buffer(indices.tobytes())
        self.va=self.ctx.vertex_array(self.program,[(vb,"3f 3f 2f","pos","normal","uv")],ib)
        self.resources=[vb,ib,self.va]
        self.key=key

    def render(self,w,h,angle,zoom,focus,runs,image,flip,preview=(0,0,0,0,0)):
        if self.frame is None or self.frame.size!=(w,h):
            if self.frame is not None:
                self.frame.release()
            self.frame=self.ctx.simple_framebuffer((w,h))
        self.frame.use()
        self.ctx.enable_only(gl.DEPTH_TEST)
        self.ctx.depth_func="<="
        self.frame.clear(21/255,51/255,72/255)
        p=self.program
        center=(0.,0.,0.)
        span=1.
        if focus is not None:
            center=tuple((focus.min(0)+focus.max(0))/2)
            span=max(float(np.ptp(focus,axis=0).max()),.001)
        p["center"].value=center
        size=1.76*min(w,h)*zoom/span
        p["scale"].value=(size/w,size/h)
        p["angle"].value=angle
        p["flipped"].value=flip
        p["amount"].value=preview[0]
        p["gloss"].value=preview[1:]
        if image is not None:
            if getattr(self,"image",None) is not image:
                if self.tex is not None:
                    self.tex.release()
                self.tex=self.ctx.texture(image.size,3,image.tobytes(),alignment=1)
                self.tex.build_mipmaps()
                self.image=image
            self.tex.use(0)
        for first,count,selected,mapped in runs:
            if focus is not None and not selected:
                continue
            p["selected"].value=selected
            p["textured"].value=mapped and image is not None
            self.va.render(gl.TRIANGLES,vertices=count,first=first)
        return Image.frombytes("RGB",(w,h),self.frame.read(components=3,alignment=1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
