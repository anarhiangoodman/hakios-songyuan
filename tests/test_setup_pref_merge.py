import pathlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class PrefMerge(unittest.TestCase):
 def test_unknown_nested_preferences_survive(self):
  source=(ROOT/'hackios-xnu-userland/userland/src/apps/songyuan_setup_prefs.m').read_text()
  a=source.index('static NSDictionary *merged');b=source.index('static BOOL syncPath',a)
  body='#import <Foundation/Foundation.h>\n'+source[a:b]+'''int main(void){@autoreleasepool {
 NSDictionary *base=@{@"unrelated":@7,@"SetupDone":@NO,@"nested":@{@"retained":@23,@"replace":@0}};
 NSDictionary *out=merged(base,@{@"SetupDone":@YES,@"nested":@{@"replace":@1}});
 if(![out[@"unrelated"] isEqual:@7] || ![out[@"SetupDone"] isEqual:@YES] || ![out[@"nested"][@"retained"] isEqual:@23] || ![out[@"nested"][@"replace"] isEqual:@1])return 1;
 if(![base[@"SetupDone"] isEqual:@NO] || ![base[@"nested"][@"replace"] isEqual:@0])return 2;
 if(![merged(@{},@{@"v":@11})[@"v"] isEqual:@11])return 3;
 return 0;}}'''
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td);(p/'t.m').write_text(body);subprocess.run(['xcrun','clang','-fobjc-arc','-framework','Foundation',p/'t.m','-o',p/'t'],check=True);subprocess.run([p/'t'],check=True)
if __name__=='__main__':unittest.main()
