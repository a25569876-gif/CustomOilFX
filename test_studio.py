import unittest
from pathlib import Path
from studio import analyse, local, Image, np


class StudioTests(unittest.TestCase):
    def test_sample(self):
        img = Image.new("RGB", (260,260), (210,154,122))
        uv = np.array([[0.,0.],[0.,1.],[1.,0.]])
        result, note = analyse(img,uv)
        self.assertIn("100%", note)
        self.assertNotEqual(result.getpixel((250,250)),img.getpixel((250,250)))
        with self.assertRaises(ValueError):
            analyse(img,uv+1)

    def test_escape(self):
        with self.assertRaises(ValueError):
            local(Path.cwd(),"../external.buf")

    def test_auto_body(self):
        from tempfile import TemporaryDirectory
        from studio import infer_bodies
        with TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"Textures").mkdir()
            tex=root/"Textures"/"test.png"
            Image.new("RGB",(260,260),(212,156,120)).save(tex)
            buffers={}
            for key,fmt,array in [
                ("position","R32G32B32_FLOAT",np.array([[0,0,0],[1,0,0],[0,0,2]],"<f4")),
                ("texcoord","R16G16_FLOAT",np.array([[0,0],[1,0],[0,1]],"<f2")),
                ("index","R32_UINT",np.tile(np.array([0,1,2],"<u4"),2000))]:
                array.tofile(root/key)
                buffers[key]=dict(format=fmt,file=key,stride=array.strides[0])
            parts={n:dict(kind=k,layer=[],diffuse=[tex.name]) for n,k in
                   [("2A.large","review"),("2B.small","exclude"),("mixed","review")]}
            runs=[dict(piece=n,at=[0,6000]) for n in parts]
            export=dict(mesh=dict(field=dict(buffers=buffers,component={"2":dict(runs=runs)})))
            infer_bodies(root,export,parts)
            self.assertEqual([v["kind"] for v in parts.values()],["body","exclude","review"])
            parts["2A.large"]["kind"]="review"
            Image.new("RGB",(260,260),"blue").save(tex)
            from studio import thumbnail
            thumbnail.cache_clear()
            infer_bodies(root,export,parts)
            self.assertEqual(parts["2A.large"]["kind"],"review")

    def test_face_reference(self):
        from studio import infer_faces
        from unittest.mock import patch
        pos=np.array([[-7,-3,119],[7,5,133],[0,2,121]],dtype=float)
        idx=np.tile([0,1,2],1000)
        rows=[{"piece":f"Part {i}", "at":[0,3000]} for i in range(4)]
        meshes={i:{"component":{"0":{"runs":[row]}}} for i,row in enumerate(rows)}
        meshes[0]["shapekeys"]={"names":["Pupil_Up_L","E_Stare"]}
        parts={i:dict(kind="exclude" if i==3 else "review",layer=[]) for i in meshes}
        with patch("studio.buffer",side_effect=[pos,idx,pos,idx,pos+[0,0,5],idx,pos,idx]):
            infer_faces(Path.cwd(),{"mesh":meshes},parts)
        self.assertEqual([p["kind"] for p in parts.values()],["face","face","review","exclude"])

    def test_moving_face_not_fringe(self):
        from studio import infer_faces
        from unittest.mock import patch
        points=np.array([[-7,-3,119],[7,5,133],[0,2,121]],dtype=float)
        idx=np.tile([0,1,2],2100)
        rows=[dict(piece="Part 0",at=[0,3300]),dict(piece="Part 2",at=[3300,3000])]
        mesh=dict(component={"0":dict(runs=rows)},shapekeys=dict(names=["Pupil","E_Stare"],moves=[[3300,3000]]))
        parts={i:dict(kind="review",layer=[]) for i in range(2)}
        with patch("studio.buffer",side_effect=[points,idx]):
            infer_faces(Path.cwd(),dict(mesh=dict(main=mesh)),parts)
        self.assertEqual([v["kind"] for v in parts.values()],["review","face"])

    def test_nested_texture_and_conflict(self):
        from studio import audit
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"Body"/"Textures"
            folder.mkdir(parents=True)
            Image.new("RGB",(260,260),"blue").save(folder/"test.png")
            xyz=np.array([[-1,0,0],[1,0,1],[0,1,4]],dtype=float)
            rows=[dict(piece=n,at=[0,3000]) for n in ["arm","Part 1","Shirt"]]
            parts={k:dict(kind=k,layer=[],diffuse=["test.png"]) for k in ("body","review","exclude")}
            mesh=dict(component={"0":dict(runs=rows)})
            with patch("studio.buffer",side_effect=[xyz,np.tile([0,1,2],1000),np.array([[0.,0.],[1.,0.],[0.,1.]])]):
                audit(root,dict(mesh=dict(Body=mesh)),parts)
            self.assertEqual([v["kind"] for v in parts.values()],["review","skip","exclude"])

class FallbackTests(unittest.TestCase):
    def classify(self, name, mixed=False, kind="review", skin=None):
        from unittest.mock import patch
        from studio import fallback_bodies
        pos=np.array([[-.22,-.08,0],[.22,.08,.88],[0,0,1.]])
        idx=np.tile([0,1,0],24000)
        run=dict(piece=name,at=[0,len(idx)])
        mesh=dict(component={"3":dict(runs=[run])})
        data=dict(kind=kind,layer=[],skin_percent=skin)
        with patch("studio.buffer",side_effect=[pos,idx]):
            fallback_bodies(Path.cwd(),dict(mesh={"main":mesh}),{name:data},mixed)
        return data["kind"]

    def test_opt_in(self):
        self.assertEqual(self.classify("Part 3"),"review")
        self.assertEqual(self.classify("Part 3",True),"body")
        self.assertEqual(self.classify("Part 3",True,skin=1),"review")

    def test_protected(self):
        self.assertEqual(self.classify("Part 3",True,"exclude"),"exclude")
        self.assertEqual(self.classify("Part 3",True,"face"),"face")
        self.assertEqual(self.classify("Body Stockings",True,skin=95),"review")

    def test_aliases(self):
        self.assertEqual(self.classify("0素体.001",skin=99),"body")
        self.assertEqual(self.classify("7@0",skin=69),"body")

    def test_hair_swap_requires_face_confirmation(self):
        import auto_adapt as aa
        from unittest.mock import patch
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/".overtone").mkdir()
            (root/"overtone.mod.toml").write_text("""format=92
[part."2"]
diffuse="Components-2 t=1234.dds"
[option.color.white.wear."2"]
diffuse="WhiteHair_abcd.dds"
""",encoding="utf8")
            (root/".overtone/export.toml").write_text("""[mesh.main.buffers]
example=1
[mesh.main.component."2"]
runs=[{piece="Part 2.001",at=[0,3000]},{piece="Part 2.002",at=[3000,3000]},{piece="EyeMask",at=[6000,3000]}]
""",encoding="utf8")
            def confirm(root, export, parts):
                self.assertEqual(parts["EyeMask"]["kind"],"exclude")
                self.assertEqual(parts["Part 2.001"]["kind"],"review")
                parts["Part 2.001"]["kind"]="face"
            with patch("studio.infer_faces",side_effect=confirm):
                parts=aa.inspect_mod(root)[2]
            self.assertEqual([v["kind"] for v in parts.values()],["face","exclude","exclude"])

    def test_size_swap(self):
        from unittest.mock import patch
        from auto_adapt import classify
        from studio import match_body_sizes
        big="4_M - 4_KK (body0, cloth==1||2, body swap)"
        small="Part 4.015"
        jacket="4_B (CLOTH, body swap)"
        doc={"option":{"body":{"0":{"show":[big,jacket]},"1":{"show":[small]}}}}
        runs=[dict(piece=name,at=[i*9000,9000]) for i,name in enumerate((big,small,jacket))]
        export={"mesh":{"main":{"component":{"4":{"runs":runs}}}}}
        uv=np.array([[0.,0.],[1.,0.],[0.,1.]])
        for same in (False,True):
            parts=classify(doc,export)
            parts[small].update(skin_percent=99.,diffuse=["B.dds"])
            parts[big]["diffuse"]=["B.dds"]
            idx=np.tile([0,1,2],9000)
            if not same:
                idx[9000]=1
            with patch("studio.buffer",side_effect=[idx,uv]):
                match_body_sizes(Path.cwd(),doc,export,parts)
            self.assertEqual(parts[big]["kind"],"body" if same else "review")
            self.assertEqual(parts[jacket]["kind"],"exclude")
