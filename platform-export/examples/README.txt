ffmpeg -f lavfi -i testsrc=duration=5:size=1280x720:rate=30 -f lavfi -i sine=duration=5 -shortest demo.mp4
python3 scripts/platformexport.py demo.mp4 --for shorts,x -o out
