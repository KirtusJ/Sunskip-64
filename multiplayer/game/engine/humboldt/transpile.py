"""Small source-to-C bridge for Sunskip-64's Humboldt dialect.

Input is the original .txt sources. Compile as part of one C translation unit
after the H runtime. This deliberately accepts just the features the game uses.
Expressions have Humboldt precedence, notably '&' before comparisons. Use a
64-bit signed H and compile C with -fwrapv. Lists and bytes are runtime handles.
"""
import ast
import re
from pathlib import Path
from argparse import ArgumentParser

TOKEN = re.compile(r'''\s+|\#.*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)'|[a-zA-Z_]\w*|0x[\da-fA-F]+|\d+|\.\.|<<|>>|[+*/%\-!<>=]=|[][(){}\-+*/=<>:,^%&|]''')
PREC = {op:i for i,group in enumerate(['or', 'and', '== != < > <= >=', '|', '^', '&', '<< >>', '+ -', '* / %'],1) for op in group.split()}
BUILTINS = set('bytes list len kind find get2 get4 get8 set2 set4 set8 paste decimal signed wmul'.split())
MARK = re.compile(r'^(const|data|fn|use)\s+',re.M)

class Transpiler:
    def __init__(self, fuse_paste=False):
        self.fuse_paste=fuse_paste
        self.constants = {'nil':'H_NIL'}
        self.literals = {}
        self.functions = {}
        self.out = []
        self.protos = []
    def intern(self, data):
        i = self.literals.setdefault(data,len(self.literals))
        return f'h_lit[{i}]'
    def parse_files(self, paths):
        parts = []
        for path in paths:
            src = path.read_text()
            marks = [m.start() for m in MARK.finditer(src)]+[len(src)]
            for start,end in zip(marks,marks[1:]):
                block = src[start:end]
                if block.startswith('use '):
                    continue
                if block.startswith('fn '):
                    name = block.split('(')[0].split()[1]
                    assert name not in self.functions, name
                    self.functions[name] = path.name
                    parts.append((path.name,src[:start].count('\n')+1,block))
                else:
                    data = re.sub(r'#.*','',block).strip()
                    category,key,value = re.fullmatch(r'(const|data)\s+(\w+)\s*=\s*(.*)',data,re.S).groups()
                    assert key not in self.constants
                    if category=='data':
                        value = self.intern(ast.literal_eval(value).encode() if value.startswith('"') else bytes.fromhex(value))
                    else:
                        value = str(int(value,0))+'LL'
                    self.constants[key] = value
        for file,line,block in parts:
            self.tokens=[]; self.pos=0
            p=0
            while p<len(block):
                m=TOKEN.match(block,p)
                if not m: raise SyntaxError((file,line,block[p:p+70]))
                word=m.group()
                if not word.startswith('#') and not word.isspace(): self.tokens.append(word)
                p=m.end()
            try:
                self.function(file,line)
            except Exception:
                print(file,line,self.tokens[max(0,self.pos-10):self.pos+12])
                raise
    def peek(self):
        return self.tokens[self.pos] if self.pos<len(self.tokens) else ''
    def take(self,expected=None):
        tok=self.tokens[self.pos]; self.pos+=1
        if expected is not None and expected!=tok: raise SyntaxError((expected,tok))
        return tok
    def eat(self,tok):
        if self.peek()==tok:
            self.take()
            return True
        return False
    def local(self,name):
        if name in self.constants: return name if name!='nil' else 'H_NIL'
        assert name.isidentifier(), name
        self.locals.add(name)
        return 'v_'+name
    def call(self,name):
        self.take('(')
        args=[]
        if not self.eat(')'):
            while True:
                args.append(self.expr())
                if self.eat(')'): break
                self.take(',')
        if name in ['join','stop']:
            return 'h_%s(%d,(H[]){%s})'%(name,len(args),','.join(args))
        # Slice operands of paste are borrowed for a single call. A slice
        # expression is always parenthesized if an outer operator follows.
        if self.fuse_paste and name=='paste' and len(args)==3 and args[2].startswith('h_slice('):
            return f'h_paste_span({args[0]},{args[1]},{args[2][8:-1]})'
        if name=='host':
            assert args[0]=='5LL'
            op=next(k.decode() for k,i in self.literals.items() if args[1]==f'h_lit[{i}]')
            assert op in ['helio_validate','helio_twice','helio_draw']
            name='h_'+op; args=args[2:]
        elif name in BUILTINS:
            name='h_'+name
        elif name not in self.functions:
            raise SyntaxError('unknown call '+name)
        return f'{name}({",".join(args)})'
    def expr(self,minimum=1):
        tok=self.take()
        if tok=='(':
            left=self.expr()
            self.take(')')
        elif tok in ('-','not','+'):
            left='('+('!' if tok=='not' else tok)+self.expr(10)+')'
        elif tok.startswith('"'):
            left=self.intern(ast.literal_eval(tok).encode())
        elif tok.startswith("'"):
            left=str(ord(ast.literal_eval(tok)))+'LL'
        elif tok[0].isdigit():
            left=str(int(tok,16 if tok.startswith('0x') else 10))+'LL'
        elif self.peek()=='(':
            left=self.call(tok)
        else:
            left=self.local(tok)
        while self.eat('['):
            pos=self.expr()
            if self.eat(':'):
                left=f'h_slice({left},{pos},{self.expr()})'
            else:
                left=f'h_get({left},{pos})'
            self.take(']')
        while PREC.get(self.peek(),0)>=minimum:
            op=self.take()
            right=self.expr(PREC[op]+1)
            if op in ('==','!='):
                left=('(!' if op=='!=' else '(')+f'h_eq({left},{right}))'
            elif op in ('>>','<<'):
                left=f'((H)((unsigned long long)({left}) {op} ({right})))'
            else:
                op={'and':'&&','or':'||'}.get(op,op)
                left=f'({left} {op} {right})'
        return left
    def block(self):
        self.take('{')
        statements=[]
        while not self.eat('}'):
            statements.append(self.stmt())
        return '{\n'+'\n'.join('  '+line for stmt in statements for line in stmt.splitlines())+'\n}'
    def stmt(self):
        kw=self.take()
        if kw in ('break','continue'): return kw+';'
        if kw=='return': return 'return '+self.expr()+';'
        if kw=='for':
            it=self.local(self.take()); self.take('in')
            lo=self.expr(); self.take('..'); hi=self.expr()
            self.num+=1; end='end_'+str(self.num)
            return f'{{ H {end}={hi}; for ({it}={lo}; {it}<{end}; ++{it}) '+self.block()+' }'
        if kw in ('if','while'):
            s=kw+' ('+self.expr()+') '+self.block()
            if kw=='if' and self.eat('else'):
                s+=' else '+(self.stmt() if self.peek()=='if' else self.block())
            return s
        if self.peek()=='(': return self.call(kw)+';'
        lhs=self.local(kw)
        indices=[]
        while self.eat('['):
            indices.append(self.expr())
            self.take(']')
        op=self.take()
        assert op in ('=','+=','-=','*=','/=','%='), op
        value=self.expr()
        if not indices: return f'{lhs} {op} {value};'
        for k in indices[:-1]: lhs=f'h_get({lhs},{k})'
        k=indices[-1]
        if op!='=':
            return f'{{ H arr_={lhs}, idx_={k}; h_set(arr_,idx_,h_get(arr_,idx_) {op[0]} ({value})); }}'
        return f'h_set({lhs},{k},{value});'
    def function(self,file,line):
        self.take('fn')
        name=self.take(); self.take('(')
        args=[]
        if not self.eat(')'):
            while True:
                args.append(self.take())
                if self.eat(')'): break
                self.take(',')
        self.num=0
        self.locals=set()
        signature=f'H {name}('+(','.join('H v_'+a for a in args) or 'void')+')'
        self.protos.append(signature+';')
        body=self.block()[1:-1]
        assert not self.peek(), self.peek()
        locals_=sorted(self.locals.difference(args))
        decl=('\n  H '+', '.join('v_'+n+'=0' for n in locals_)+';') if locals_ else ''
        self.out.append(f'/* {file}:{line} */\n'+signature+' {'+decl+body+'  return 0;\n}')
    def emit(self):
        yield '/* Generated by transpile.py from Humboldt. Runtime must precede this header. */'
        if self.fuse_paste:
            yield '''/* A source slice consumed immediately by paste() never needs an object. */
static inline H h_paste_span(H dst,H start,H src,H i,H j){
 CHECK(i>=0&&i<=j&&j<=h_len(src)&&h_kind(src)==2);
 CHECK(start>=0&&start<=h_len(dst)-(j-i));
 memmove(ptr(dst)+start,ptr(src)+i,(size_t)(j-i));
 return dst;
}'''
        yield f'static H h_lit[{len(self.literals)}];'
        yield 'static void h_literals(void) {'
        for b,i in self.literals.items():
            s=''.join('\\%03o'%k for k in b)
            yield f'  h_lit[{i}]=h_str("{s}",{len(b)});'
        yield '}'
        for k,v in self.constants.items():
            if k!='nil': yield f'#define {k} ({v})'
        yield from self.protos
        yield from self.out
if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='Root of the Sunskip-64 checkout')
    parser.add_argument('out',type=Path)
    parser.add_argument('--fuse-paste',action='store_true',
                        help='Eliminate temporary slice objects consumed immediately by paste')
    args=parser.parse_args()
    compiler=Transpiler(args.fuse_paste)
    compiler.parse_files([args.source/'Heliograph'/'shared'/f'{name}.txt' for name in ('hud','scene')]+sorted((args.source/'game').glob('*.txt')))
    args.out.write_text('\n'.join(compiler.emit())+'\n')
    print(f'{len(compiler.functions)} functions, {len(compiler.literals)} literal byte arrays')
