import sys,json,pyte
cols,rows=int(sys.argv[2]),int(sys.argv[3]); t=float(sys.argv[4]) if len(sys.argv)>4 else 1e9
s=pyte.Screen(cols,rows); st=pyte.ByteStream(s)
for l in open(sys.argv[1]):
    a,d=json.loads(l)
    if a>t: break
    st.feed(d.encode("latin1"))
print("\n".join(x.rstrip() for x in s.display))
