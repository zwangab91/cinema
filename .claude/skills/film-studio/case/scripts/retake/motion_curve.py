import sys, subprocess, numpy as np
# mean abs frame difference per half second (grey, 160x90) to spot frozen stretches
for f in sys.argv[1:]:
    raw = subprocess.run(["ffmpeg","-v","error","-i",f,"-vf","scale=160:90,format=gray","-f","rawvideo","-"],capture_output=True).stdout
    a = np.frombuffer(raw,np.uint8).reshape(-1,90,160).astype(np.float32)
    d = np.abs(np.diff(a,axis=0)).mean(axis=(1,2))
    fps=24; out=[]
    for i in range(0,len(d),12):
        out.append(f"{i/fps:4.1f}:{d[i:i+12].mean():.2f}")
    print(f.split('/')[-1], " ".join(out))
