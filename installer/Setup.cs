using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Text;
[assembly: AssemblyTitle("Mitsuba Setup")]
[assembly: AssemblyDescription("Mitsuba Guide - local Windows setup")]
[assembly: AssemblyVersion("0.1.0.0")]
class Setup {
    static string Q(string s) { return "\"" + s + "\""; }
    static string Hash(Stream s) { using (var h=SHA256.Create()) return BitConverter.ToString(h.ComputeHash(s)).Replace("-","").ToLowerInvariant(); }
    static void Extract(string root) {
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip")) {
            if(stream==null || Hash(stream)!=PayloadInfo.Sha256) throw new IOException("Payload checksum mismatch.");
            stream.Position=0;
            using(var z=new ZipArchive(stream,ZipArchiveMode.Read)) {
                string prefix=Path.GetFullPath(root)+Path.DirectorySeparatorChar;
                foreach(var entry in z.Entries) {
                    if(entry.FullName.IndexOf(':')>=0) throw new IOException("Invalid archive path");
                    string dest=Path.GetFullPath(Path.Combine(root,entry.FullName));
                    if(!dest.StartsWith(prefix,StringComparison.OrdinalIgnoreCase)) throw new IOException("Invalid archive path");
                    if(String.IsNullOrEmpty(entry.Name)) { Directory.CreateDirectory(dest); continue; }
                    Directory.CreateDirectory(Path.GetDirectoryName(dest));
                    using(var input=entry.Open()) using(var output=new FileStream(dest,FileMode.CreateNew)) input.CopyTo(output);
                }
            }
        }
    }
    static void CheckDir(string path) {
        if (Directory.Exists(path) && (File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)
            throw new IOException("Unexpected directory link: "+path);
    }
    static void Shortcut(string root,bool smoke) {
        string where=smoke?Path.Combine(root,"test-shortcuts"):Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        Directory.CreateDirectory(where);
        string path=Path.Combine(where,"Mitsuba.lnk");
        string python=Path.Combine(root,"runtime","python.exe");
        string args=Q(Path.Combine(root,"installer","launch.py"));
        Type t=Type.GetTypeFromProgID("WScript.Shell");
        dynamic shell=Activator.CreateInstance(t);
        dynamic link=shell.CreateShortcut(path);
        if(File.Exists(path) && (!String.Equals((string)link.TargetPath,python,StringComparison.OrdinalIgnoreCase) || (string)link.Arguments!=args))
            throw new IOException("An unrelated Mitsuba shortcut already exists. It was not changed.");
        link.TargetPath=python;
        link.Arguments=args;
        link.WorkingDirectory=root;
        link.IconLocation=python+",0";
        link.Description="Mitsuba - local tax guide";
        link.Save();
        if(!File.Exists(path)) throw new IOException("Shortcut was not created.");
        Console.WriteLine("Shortcut: "+path);
    }
    [STAThread] static int Main(string[] args) {
        Console.OutputEncoding=new UTF8Encoding(false);
        bool smoke=args.Length==1 && args[0]=="--smoke-test";
        bool fullTest=args.Length==1 && args[0]=="--full-test";
        bool test=smoke||fullTest;
        int result=1;
        try {
            if(args.Length!=0 && !test) throw new ArgumentException("Unsupported argument.");
            if(!Environment.Is64BitOperatingSystem || Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE")=="ARM64")
                throw new PlatformNotSupportedException("Windows x64 required.");
            string parent=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),test?"MitsubaGuide-SetupTest":"MitsubaGuide");
            string root=Path.Combine(parent,"v0.1");
            using(var mutex=new Mutex(false,test?"Local\\MitsubaGuideSetupTest":"Local\\MitsubaGuideSetup")) {
                bool locked=false;
                try { try {locked=mutex.WaitOne(0);} catch(AbandonedMutexException){locked=true;}
                    if(!locked) throw new IOException("Setup is already running.");
                    Console.WriteLine("Mitsuba Guide セットアップ / Windows x64");
                    Console.WriteLine("国税庁の公開資料のみ取得します。質問や個人情報は送信しません。");
                    Console.WriteLine("初回は全記事の取得に15分以上かかることがあります。");
                    CheckDir(parent); Directory.CreateDirectory(parent); CheckDir(root);
                    var marker=Path.Combine(root,"payload.sha256");
                    if(!Directory.Exists(root)) {
                        Console.WriteLine("[1/5] 実行環境を展開しています...");
                        string stage=Path.Combine(parent,"staging-"+Guid.NewGuid().ToString("N"));
                        Directory.CreateDirectory(stage); Extract(stage);
                        File.WriteAllText(Path.Combine(stage,"payload.sha256"),PayloadInfo.Sha256);
                        Directory.Move(stage,root);
                    } else if(!File.Exists(marker) || File.ReadAllText(marker)!=PayloadInfo.Sha256) {
                        throw new IOException("Existing installation has a different version; not overwritten.");
                    } else Console.WriteLine("[1/5] 実行環境は展開済みです。");
                    var p=new ProcessStartInfo(Path.Combine(root,"runtime","python.exe"),Q(Path.Combine(root,"installer","setup_flow.py"))+(smoke?" --limit 20":""));
                    p.WorkingDirectory=root; p.UseShellExecute=false;
                    p.EnvironmentVariables["PYTHONUTF8"]="1"; p.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
                    using(var proc=Process.Start(p)){proc.WaitForExit(); if(proc.ExitCode!=0) throw new IOException("資料取得または動作確認が未完了です。ログを確認し、同じセットアップを再実行してください。");}
                    Console.WriteLine("[5/5] ショートカットを作成しています...");
                    Shortcut(root,test);
                    Console.WriteLine("完了！ "+(smoke?"試験用20件（全件ではありません）": "動作確認済み。"));
                    Console.WriteLine("デスクトップのMitsubaを開いてください。");
                    result=0;
                } finally {if(locked) mutex.ReleaseMutex();}
            }
        } catch(Exception e) {Console.Error.WriteLine("セットアップを完了できませんでした: "+e.Message);}
        if(!test && !Console.IsInputRedirected) {Console.WriteLine("Enterキーで閉じます。"); Console.ReadLine();}
        return result;
    }
}
