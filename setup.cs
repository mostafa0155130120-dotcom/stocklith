using System;
using System.IO;
using System.Windows.Forms;
using System.IO.Compression;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Reflection;
class MalekSetup {
 [STAThread] static int Main(string[] args) {
    bool check=args.Length==2&&args[0]=="--extract-test";
    string target=check?Path.GetFullPath(args[1]):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MalekInventory");
    try{
      if(Directory.Exists(target))throw new IOException("المجلد موجود بالفعل. لن يتم استبدال بياناتك.\n"+target);
      if(!check && MessageBox.Show("تثبيت ملك على الجهاز؟\n"+target+"\nيلزم توفر مساحة ١٢ جيجا وصوت عربي في ويندوز للرد الصوتي.","ملك",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
      using(var file=File.OpenRead(Assembly.GetExecutingAssembly().Location)){
        file.Position=file.Length-40;
        var reader=new BinaryReader(file);
        long offset=reader.ReadInt64();
        byte[] expected=reader.ReadBytes(32);
        if(offset<=0||offset>=file.Length-40)throw new IOException("Invalid package");
        file.Position=offset;
        using(var hash=SHA256.Create()){
          long size=file.Length-40-offset;
          byte[] block=new byte[1048576];
          while(size>0){
            int n=file.Read(block,0,(int)Math.Min(size,block.Length));
            if(n==0)throw new EndOfStreamException();
            hash.TransformBlock(block,0,n,block,0);
            size-=n;
          }
          hash.TransformFinalBlock(block,0,0);
          if(!System.Linq.Enumerable.SequenceEqual(hash.Hash,expected))throw new IOException("Installation files are damaged.");
        }
        file.Position=0;
        using(var zip=new ZipArchive(file,ZipArchiveMode.Read,true)){
           var entries=zip.Entries;
           if(entries.Count<10||zip.GetEntry("Malek.exe")==null)throw new IOException("Incomplete package");
           Directory.CreateDirectory(target);
           foreach(var e in entries){
              var path=Path.GetFullPath(Path.Combine(target,e.FullName));
              if(!path.StartsWith(target+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new IOException("Invalid path");
              Directory.CreateDirectory(Path.GetDirectoryName(path));
              using(var dest=File.Open(path,FileMode.CreateNew,FileAccess.Write))
              using(var src=e.Open())src.CopyTo(dest);
           }
        }
      }
      if(!check){
        string exe=Path.Combine(target,"Malek.exe");
        string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"Malek.lnk");
        if(!File.Exists(link)){
          dynamic w=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
          dynamic sc=w.CreateShortcut(link);
          sc.TargetPath=exe;sc.WorkingDirectory=target;sc.Save();
        }
        Process.Start(exe);
      }
      return 0;
    }catch(Exception ex){if(check)File.WriteAllText(target+".error.txt",ex.ToString());else MessageBox.Show(ex.Message,"Malek");return 1;}
 }
}
