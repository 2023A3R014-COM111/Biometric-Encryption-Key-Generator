"""
Run this ONCE before using the app:
  python setup.py

This builds the Windows Hello C# helper.
Takes about 10-20 seconds.
"""
import subprocess, os, sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
HELPER_DIR = os.path.join(SCRIPT_DIR, "wh_helper")
HELPER_EXE = os.path.join(HELPER_DIR, "bin", "Release",
                           "net9.0-windows10.0.19041.0", "wh_helper.exe")

print("="*50)
print("  BIOMETRIC KEY GENERATOR — SETUP")
print("="*50)

# Check dotnet
print("\n[1/3] Checking .NET SDK...")
r = subprocess.run(["dotnet", "--version"], capture_output=True, text=True)
if r.returncode != 0:
    print("✗ .NET SDK not found!")
    print("  Install: winget install Microsoft.DotNet.SDK.9")
    sys.exit(1)
print(f"  ✓ .NET {r.stdout.strip()}")

# Check helper folder
print("\n[2/3] Checking wh_helper folder...")
if not os.path.exists(HELPER_DIR):
    print(f"  ✗ Not found: {HELPER_DIR}")
    print("  Make sure wh_helper/ folder is next to this script.")
    sys.exit(1)
print(f"  ✓ Found: {HELPER_DIR}")

# Build
print("\n[3/3] Building Windows Hello helper...")
r = subprocess.run(
    ["dotnet", "build", HELPER_DIR, "-c", "Release"],
    capture_output=True, text=True, timeout=120
)
if r.returncode == 0:
    print("  ✓ Build successful!")
    print(f"  ✓ Exe: {HELPER_EXE}")
else:
    print("  ✗ Build failed:")
    print(r.stderr[:500])
    sys.exit(1)

# Verify exe exists
if os.path.exists(HELPER_EXE):
    print("\n" + "="*50)
    print("  ✓ SETUP COMPLETE!")
    print("  Run the app with:  python app.py")
    print("="*50)
else:
    print(f"\n✗ Exe not found at expected path: {HELPER_EXE}")
    print("  Check build output above.")
