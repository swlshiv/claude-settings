import re,sys
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
s,n=re.subn(r'<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n',lambda m:m[1]+'\n\n'+m[2],s,flags=re.S)
assert n==1 and '<<<<<<<' not in s and '>>>>>>>' not in s,n
open(p,'w',encoding='utf-8').write(s)
