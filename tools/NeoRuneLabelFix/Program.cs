using UAssetAPI;using UAssetAPI.UnrealTypes;using UAssetAPI.ExportTypes;using UAssetAPI.Kismet.Bytecode;using UAssetAPI.Kismet.Bytecode.Expressions;
// Replace the single "$font = GetDefaultFont()" in NeoRuneMark.Build with a jump to its existing fallback.
var a=new UAsset(args[0],EngineVersion.VER_UE5_6);int done=0;
foreach(var f in a.Exports.OfType<FunctionExport>()){
 if(f.ObjectName.ToString()!="Build"||f.ScriptBytecode==null)continue;
 var list=f.ScriptBytecode.ToList();int off=0;
 for(int i=0;i<list.Count;i++){
  int size=(int)list[i].GetSize(a);
  if(off==263){
   if(list[i] is not EX_Let let||let.Expression is not EX_CallMath c||c.StackNode.ToImport(a).ObjectName.ToString()!="GetDefaultFont")throw new Exception("Unexpected instruction at 263: "+list[i].GetType().Name);
   if(size!=28)throw new Exception("Unexpected size "+size);
   var r=new List<KismetExpression>{new EX_Jump{CodeOffset=325}};for(int k=0;k<size-5;k++)r.Add(new EX_Nothing());
   list.RemoveAt(i);list.InsertRange(i,r);done++;break;}
  off+=size;}
 f.ScriptBytecode=list.ToArray();}
if(done!=1)throw new Exception("Expected one replacement, got "+done);
a.Write(args[0]);Console.WriteLine("patched");
