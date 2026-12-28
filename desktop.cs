using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
class Malek {
    [STAThread] static void Main() {
        string dir=AppDomain.CurrentDomain.BaseDirectory;
        string python=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),@"miniconda3\python.exe");
        string portable=Path.Combine(dir,@"runtime\python\python.exe");
        if(File.Exists(portable))python=portable;
        bool conda=File.Exists(python);
        try {
            var info=new ProcessStartInfo(conda?python:"py.exe",(conda?"":"-3.14 ")+"-X utf8 server.py");
            info.WorkingDirectory=dir;
            info.UseShellExecute=false;
            info.CreateNoWindow=true;
            using(var child=Process.Start(info)) {
                child.WaitForExit();
                if(child.ExitCode!=0)MessageBox.Show("Please run Start.cmd to view the error.","Malek");
            }
        } catch(Exception ex){MessageBox.Show(ex.Message,"Malek");}
    }
}
