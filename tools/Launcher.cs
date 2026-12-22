// Lanzador de Windows para la distribución portátil de Crystal Survivor.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Crystal Survivor")]
[assembly: AssemblyProduct("Crystal Survivor")]
[assembly: AssemblyVersion("0.1.0.0")]

internal static class Launcher
{
    [STAThread]
    private static int Main()
    {
        string root = Path.GetFullPath(Path.GetTempPath());
        string folder = Path.Combine(root, "CrystalSurvivor-" + Guid.NewGuid().ToString("N"));
        try
        {
            using (Stream data = Assembly.GetExecutingAssembly().GetManifestResourceStream("game.zip"))
            using (ZipArchive archive = new ZipArchive(data, ZipArchiveMode.Read))
                archive.ExtractToDirectory(folder);

            var start = new ProcessStartInfo(Path.Combine(folder, "pythonw.exe"), "-I -B main.py");
            start.WorkingDirectory = folder;
            start.UseShellExecute = false;
            start.EnvironmentVariables["PYGAME_HIDE_SUPPORT_PROMPT"] = "1";
            using (Process game = Process.Start(start))
            {
                game.WaitForExit();
                if (game.ExitCode != 0)
                    throw new Exception("El juego se cerró con el código " + game.ExitCode + ".");
            }
            return 0;
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "Crystal Survivor", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        finally
        {
            // Limpiar exclusivamente la carpeta única creada para esta sesión.
            try
            {
                var dir = new DirectoryInfo(folder);
                if (dir.Exists && dir.Parent.FullName.TrimEnd('\\') == root.TrimEnd('\\')
                    && !dir.Attributes.HasFlag(FileAttributes.ReparsePoint))
                    dir.Delete(true);
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }
}
