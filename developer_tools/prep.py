import re,sys,os
def subfn(code,name):
    out=[];i=0
    pat=re.compile(r'(?<![\w.#])'+name+r'\s*\(')
    while True:
        m=pat.search(code,i)
        if not m: out.append(code[i:]);break
        out.append(code[i:m.start()])
        j=m.end();depth=1
        while depth:
            c=code[j]
            if c=='(':depth+=1
            elif c==')':depth-=1
            j+=1
        inner=subfn(code[m.end():j-1],name)
        out.append('(%s+(%s))[0]'%('9000000' if name=='slider' else '9100000',inner))
        i=j
    return ''.join(out)
def sections(path):
    t=open(path,encoding='utf-8').read()
    secs={};cur=None;buf=[];imports=[]
    for line in t.split('\n'):
        if line.startswith('@'):
            if cur: secs[cur]='\n'.join(buf)
            cur=line.split()[0];buf=[]
        elif cur: buf.append(line)
        elif line.startswith('import '): imports.append(line[7:].strip())
    if cur: secs[cur]='\n'.join(buf)
    for k in secs:
        c=secs[k]
        c=subfn(subfn(c,'slider'),'spl')
        secs[k]=c
    return secs,imports
def emit(path,outdir,tag,libroot=None):
    secs,imports=sections(path); args=[]
    os.makedirs(outdir,exist_ok=True)
    n=0
    for imp in imports:
        ls,_=sections(os.path.join(libroot,imp))
        f=os.path.join(outdir,'%s_%02d_%s_init.eel'%(tag,n,os.path.basename(imp)));n+=1
        open(f,'w').write(ls.get('@init',''));args+=['1',f]
    for k in ['@init','@slider','@block','@sample','@serialize','@gfx']:
        if k in secs:
            f=os.path.join(outdir,'%s_%02d_main_%s.eel'%(tag,n,k[1:]));n+=1
            open(f,'w').write(secs[k]);args+=['1' if k=='@init' else '0',f]
    print(' '.join(args))
emit(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4] if len(sys.argv)>4 else None)
