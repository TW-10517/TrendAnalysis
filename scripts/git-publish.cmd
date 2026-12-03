@echo off
rem One-time: turn this folder into the git repository built by Claude and push it to GitHub.
rem Uses your own git login. Run from anywhere: scripts\git-publish.cmd
cd /d "%~dp0\.."
if exist .git (
  echo This folder already has a .git folder. Nothing done.
  pause
  exit /b 1
)
if not exist ..\ai-rec-monitor.bundle (
  echo ..\ai-rec-monitor.bundle not found next to this folder.
  pause
  exit /b 1
)
git init -b main || goto :fail
git fetch --update-head-ok ..\ai-rec-monitor.bundle "refs/heads/*:refs/heads/*" || goto :fail
rem Work on the latest branch; the files here already match it, so nothing is overwritten.
git symbolic-ref HEAD refs/heads/feature/p3-analysis
git reset -q
git status --short
git remote add origin https://github.com/TW-10517/TrendAnalysis.git || goto :fail
git push -u origin main feature/p1-p2-foundation-collection feature/p3-analysis || goto :fail
echo.
echo Done. Branches pushed: main, feature/p1-p2-foundation-collection, feature/p3-analysis
pause
exit /b 0
:fail
echo Something failed above. Copy the messages and send them to Claude.
pause
exit /b 1
