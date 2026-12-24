import re,sys
src=open('/private/tmp/claude-501/s/940648382709/scratchpad/port5446.py').read()
sys.argv=['x',sys.argv[1]]
exec(compile(src.split('\nport("merge/merge.py"')[0],'port','exec'))
drop_moved("merge/merge.py")
p='hooks/guard_stream.py'
t=open(p).read()
m=re.search(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n",t,re.S)
t=t[:m.start()]+m.group(2).replace("in merge/merge.py: -C","in merge/merge_args.py: -C")+t[m.end():]
open(p,'w').write(t)
