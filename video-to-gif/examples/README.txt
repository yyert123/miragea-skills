ffmpeg -f lavfi -i testsrc=duration=6:size=1280x720:rate=30 demo.mp4
python3 scripts/videogif.py demo.mp4 --start 1 --dur 3 --formats gif,webp,mp4 --max-mb 5 -o out
