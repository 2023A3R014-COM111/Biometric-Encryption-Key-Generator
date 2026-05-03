using System;
using System.Threading.Tasks;
using System.Runtime.InteropServices;
using Windows.Security.Credentials.UI;
using WinRT;

class Program {
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] static extern IntPtr FindWindow(string cls, string win);
    [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr hWnd);
    [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool attach);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hWnd, IntPtr pid);
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();

    static void ForceForeground(IntPtr hwnd) {
        uint cur = GetCurrentThreadId();
        uint fore = GetWindowThreadProcessId(GetForegroundWindow(), IntPtr.Zero);
        AttachThreadInput(fore, cur, true);
        BringWindowToTop(hwnd);
        SetForegroundWindow(hwnd);
        AttachThreadInput(fore, cur, false);
    }

    static async Task<int> Main(string[] args) {
        // Hide our console window immediately
        ShowWindow(GetConsoleWindow(), 0);

        string message = args.Length > 0
            ? args[0]
            : "Biometric Encryption Key Generator\nScan your finger to continue.";

        try {
            var avail = await UserConsentVerifier.CheckAvailabilityAsync().AsTask();
            if (avail != UserConsentVerifierAvailability.Available) {
                Console.WriteLine($"UNAVAILABLE:{avail}"); return 1;
            }

            // Small delay so the calling app can settle, then we pop up
            await Task.Delay(300);

            // Find the Windows Hello dialog after requesting it
            var verifyTask = UserConsentVerifier.RequestVerificationAsync(message).AsTask();

            // Try to bring the prompt to front after a short delay
            await Task.Delay(500);
            var helloHwnd = FindWindow("Credential Dialog Xaml Host", null);
            if (helloHwnd == IntPtr.Zero)
                helloHwnd = FindWindow("Windows Security", null);
            if (helloHwnd == IntPtr.Zero)
                helloHwnd = FindWindow("Xaml_WindowedPopupClass", null);
            if (helloHwnd != IntPtr.Zero)
                ForceForeground(helloHwnd);

            var result = await verifyTask;

            if (result == UserConsentVerificationResult.Verified) {
                Console.WriteLine("VERIFIED"); return 0;
            } else if (result == UserConsentVerificationResult.Canceled) {
                Console.WriteLine("CANCELLED"); return 2;
            } else {
                Console.WriteLine($"FAILED:{result}"); return 3;
            }
        } catch (Exception ex) {
            Console.WriteLine($"ERROR:{ex.Message}"); return 4;
        }
    }
}
