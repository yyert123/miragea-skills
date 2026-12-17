Try: ffmpeg -f lavfi -i "sine=f=220:d=4,volume=0.05" quiet.wav && python3 ../scripts/polish.py quiet.wav --preset podcast
