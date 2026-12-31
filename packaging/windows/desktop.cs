using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

class Stocklith {
    const string Title = "Stocklith";
    static readonly string Dir = AppDomain.CurrentDomain.BaseDirectory;

    static string Secret(string title, int min, bool repeat) {
        using (var form = new Form()) {
            form.Text = Title;
            form.Width = 475;
            form.Height = repeat ? 235 : 175;
            form.StartPosition = FormStartPosition.CenterScreen;
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.RightToLeft = RightToLeft.Yes;
            form.MaximizeBox = false;
            form.MinimizeBox = false;
            form.Controls.Add(new Label {Text=title, Left=22, Top=15, Width=405});
            var first = new TextBox {UseSystemPasswordChar=true, MaxLength=256, Left=22, Top=41, Width=405};
            var second = new TextBox {UseSystemPasswordChar=true, MaxLength=256, Left=22, Top=97, Width=405};
            form.Controls.Add(first);
            if (repeat) {
                form.Controls.Add(new Label {Text="كرر كلمة المرور", Left=22, Top=73, Width=405});
                form.Controls.Add(second);
            }
            var ok = new Button {Text="متابعة", Left=307, Width=120, Top=repeat?140:80};
            form.Controls.Add(ok);
            ok.Click += delegate {
                if (first.Text.Trim().Length < min || (repeat && first.Text != second.Text)) {
                    MessageBox.Show("راجع طول الكلمة وتطابق الخانتين.", Title);
                    return;
                }
                form.DialogResult=DialogResult.OK;
            };
            form.AcceptButton=ok;
            return form.ShowDialog()==DialogResult.OK ? first.Text : null;
        }
    }

    static string Encode(string s) { return Convert.ToBase64String(Encoding.UTF8.GetBytes(s)); }
    static bool FirstRun(string python) {
        var mode = MessageBox.Show("عندك ملف استرداد مشفّر لمحل موجود؟\nنعم لاسترداد المحل بعد إيقاف الجهاز القديم.\nلا لبدء محل جديد.", Title, MessageBoxButtons.YesNoCancel);
        if (mode!=DialogResult.Yes) return mode==DialogResult.No;
        using(var file = new OpenFileDialog {Filter="Stocklith|*.stocklith"}) {
            if(file.ShowDialog()!=DialogResult.OK) return false;
            string phrase=Secret("عبارة استرداد الملف المشفّر",16,false);
            if(phrase==null) return false;
            var setup = new ProcessStartInfo(python,"-X utf8 recovery.py --wizard") {
                CreateNoWindow=true, UseShellExecute=false, WorkingDirectory=Dir,
                RedirectStandardInput=true, RedirectStandardOutput=true
            };
            using(var child=Process.Start(setup)) {
                using(var input=child.StandardInput) {
                    input.WriteLine(Encode(file.FileName));
                    input.WriteLine(Encode(phrase));
                    input.Flush();
                    string preview=child.StandardOutput.ReadLine();
                    if(String.IsNullOrEmpty(preview)) throw new IOException("راجع عبارة الاسترداد وسلامة الملف والإصدار.");
                    string summary=Encoding.UTF8.GetString(Convert.FromBase64String(preview));
                    if(MessageBox.Show(summary+"\nهل أوقفت الجهاز القديم وتأكدت من اسم المحل وتاريخ النسخة؟\nأعد إضافة الموظفين وتفعيل الترخيص وربط الأجهزة بعد الاسترداد.",Title,MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes) return false;
                    string password=Secret("كلمة مرور جديدة لصاحب المحل من ١٠ حروف على الأقل",10,true);
                    if(password==null) return false;
                    input.WriteLine(Encode(password));
                    input.Flush();
                }
                child.StandardOutput.ReadToEnd();
                child.WaitForExit();
                if(child.ExitCode!=0) throw new IOException("الاسترداد لم يكتمل. اقفل البرنامج وراجع المساحة والملف قبل المحاولة تاني.");
                MessageBox.Show("تم التحقق من سجلات المحل. استخدم كلمة المرور الجديدة.",Title);
                return true;
            }
        }
    }

    [STAThread] static void Main() {
        Application.EnableVisualStyles();
        string portable=Path.Combine(Dir,@"runtime\python\python.exe");
        string python=File.Exists(portable)?portable:Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),@"miniconda3\python.exe");
        bool available=File.Exists(python);
        try {
            if(File.Exists(Path.Combine(Dir,@"recovery\pending"))) throw new IOException("في تحديث غير مكتمل. شغّل أداة التحديث الموثوقة لاستعادة الإصدار السابق الأول.");
            if (File.Exists(portable) && !Directory.Exists(Path.Combine(Dir,"data")) &&
                !File.Exists(Path.Combine(Dir,"opening.gz")) && !FirstRun(python)) return;
            var info=new ProcessStartInfo(available?python:"py.exe",(available?"":"-3.14 ")+"-X utf8 server.py");
            info.WorkingDirectory=Dir;
            info.UseShellExecute=false;
            info.CreateNoWindow=true;
            using(var child=Process.Start(info)) {
                child.WaitForExit();
                if(child.ExitCode!=0)MessageBox.Show("تعذر تشغيل البرنامج. راجع دعم التثبيت.",Title);
            }
        } catch(Exception ex){MessageBox.Show(ex.Message,Title);}
    }
}
