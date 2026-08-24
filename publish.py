#!/usr/bin/env python3
"""
Helper script to publish ai-repo-mapper to PyPI.
Run this after creating a PyPI account.
"""
import subprocess
import sys
import shutil
import os

def main():
    print("=" * 60)
    print("AI Repo Mapper — PyPI Publisher")
    print("=" * 60)
    
    # Step 1: Clean old builds
    print("\n[1/5] Cleaning old builds...")
    for d in ["dist", "build", "ai_repo_mapper.egg-info"]:
        if os.path.exists(d):
            shutil.rmtree(d)
            print(f"  Removed {d}/")
    
    # Step 2: Install build tools
    print("\n[2/5] Installing build tools...")
    subprocess.run([sys.executable, "-m", "pip", "install", "build", "twine"], check=True)
    
    # Step 3: Build package
    print("\n[3/5] Building package...")
    subprocess.run([sys.executable, "-m", "build"], check=True)
    
    # Step 4: Upload to TestPyPI (optional)
    print("\n[4/5] Upload to TestPyPI? (recommended for testing)")
    answer = input("  Enter 'y' to upload to TestPyPI, or 'n' to skip: ").strip().lower()
    if answer == "y":
        print("  Uploading to TestPyPI...")
        subprocess.run([sys.executable, "-m", "twine", "upload", "--repository", "testpypi", "dist/*"], check=True)
        print("  ✅ Uploaded to TestPyPI!")
        print("  Test with: pip install --index-url https://test.pypi.org/simple/ ai-repo-mapper")
    
    # Step 5: Upload to real PyPI
    print("\n[5/5] Upload to real PyPI?")
    answer = input("  Enter 'y' to upload to PyPI, or 'n' to skip: ").strip().lower()
    if answer == "y":
        print("  Uploading to PyPI...")
        subprocess.run([sys.executable, "-m", "twine", "upload", "dist/*"], check=True)
        print("  ✅ Uploaded to PyPI!")
        print("  Now anyone can install: pip install ai-repo-mapper")
    
    print("\n" + "=" * 60)
    print("Done! Check dist/ for build artifacts.")
    print("=" * 60)

if __name__ == "__main__":
    main()
