using System;
using System.Diagnostics;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Text.RegularExpressions;
class Publisher : Form {
 static string root=AppDomain.CurrentDomain.BaseDirectory;
 static string folder=Path.Combine(root,"Licenses");
 static string KeyDir=Path.GetFullPath(Path.Combine(root,@"..\work\private-issuer"));
 static string Issue(string machine,string name,int days,bool test){
    if(!Regex.IsMatch(machine,"^[A-F0-9]{24}$") || !Regex.IsMatch(name,@"^[\p{L}\p{M}\p{N} ._-]{1,70}$"))throw new Exception("راجع كود الجهاز واسم المحل. استخدم حروف وأرقام ومسافات.");
    foreach(var ext in new[]{"key","pub"})if(!File.Exists(Path.Combine(KeyDir,"issuer."+ext)))throw new Exception("مفتاح الناشر مش موجود. استرجع النسخة الأصلية.");
    if(test)return "ok";
    var si=new ProcessStartInfo(Path.Combine(root,@"Malek\runtime\python\python.exe"),
      "-X utf8 Malek\\issue_license.py \"..\\work\\private-issuer\" --machine "+machine+" --customer \""+name+"\" --days "+days);
    si.CreateNoWindow=true;si.UseShellExecute=false;si.WorkingDirectory=root;
    using(var p=Process.Start(si)){p.WaitForExit();if(p.ExitCode!=0)throw new Exception("حصل خطأ في إصدار الترخيص");}
    Directory.CreateDirectory(folder);
    var target=Path.Combine(folder,machine+"-"+DateTime.Now.ToString("yyyyMMdd-HHmmssfff")+".json");
    File.Copy(Path.Combine(KeyDir,machine+".json"),target);
    File.AppendAllText(Path.Combine(folder,"history.txt"),String.Join("\t",DateTime.Now.ToString("s"),name,machine,days==0?"دائم":DateTime.Today.AddDays(days).ToString("yyyy-MM-dd"),Path.GetFileName(target))+Environment.NewLine);
    return target;
 }
 Publisher(){
    Text="ملك الياباني  |  إدارة التراخيص"; Font=new Font("Segoe UI",12);
    ClientSize=new Size(530,430);RightToLeft=RightToLeft.Yes;BackColor=Color.White;
    StartPosition=FormStartPosition.CenterScreen;MaximizeBox=false;FormBorderStyle=FormBorderStyle.FixedDialog;
    var title=new Label{Text="إصدار أو تجديد ترخيص",Bounds=new Rectangle(25,20,480,45),ForeColor=Color.Teal,Font=new Font(Font,FontStyle.Bold)};
    var name=new TextBox{Bounds=new Rectangle(25,96,480,35)};
    var code=new TextBox{Bounds=new Rectangle(25,178,480,35),RightToLeft=RightToLeft.No};
    var days=new NumericUpDown{Bounds=new Rectangle(25,232,140,34),Maximum=36500};
    var create=new Button{Text="إصدار ملف التفعيل",Bounds=new Rectangle(210,302,295,54),BackColor=Color.Teal,ForeColor=Color.White,FlatStyle=FlatStyle.Flat};
    var log=new Button{Text="ملفات وسجل",Bounds=new Rectangle(25,302,170,54)};
    log.Click+=(o,e)=>{Directory.CreateDirectory(folder);Process.Start("explorer.exe","\""+folder+"\"");};
    create.Click+=(o,e)=>{try{
       var file=Issue(code.Text.Trim().ToUpperInvariant(),name.Text.Trim(),(int)days.Value,false);
       Process.Start("explorer.exe","/select,\""+file+"\"");
    }catch(Exception ex){MessageBox.Show(ex.Message);}};
    Controls.AddRange(new Control[]{title,name,code,days,create,log,
      new Label{Text="اسم المحل",Bounds=new Rectangle(25,62,480,30)},
      new Label{Text="كود الجهاز من شاشة التفعيل",Bounds=new Rectangle(25,144,480,30)},
      new Label{Text="المدة بالأيام من النهارده (صفر للدائم)",Bounds=new Rectangle(170,232,335,42)},
      new Label{Text="ابعت للعميل ملف JSON بس. احتفظ بمفتاح الناشر عندك.",Bounds=new Rectangle(25,375,480,50)}});
 }
 [STAThread]static int Main(string[] args){
    if(args.Length==1&&args[0]=="--self-test"){
        Issue(new string('0',24),"تجربة",30,true);
        try{Issue("bad","test",0,true);return 1;}catch{return 0;}
    }
    Application.EnableVisualStyles(); Application.Run(new Publisher());return 0;
 }
}
