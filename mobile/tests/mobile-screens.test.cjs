// Offline shallow screen checks, not native UI tests. Run with node --test tests/mobile-screens.test.cjs
// Use the project's compiler. Fake hooks model an initial mount and an async state update.
// No network, devices, user data, native libraries or third-party test dependencies.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const root = path.resolve(__dirname,'../src');
const compiled = new Map();
const tick = () => new Promise(done => setImmediate(done));
function fixture(name) {
  switch (name) {
    case 'fetchAdminOverview': return {students:{total:0,active:0},teachers:{total:0,active:0},
      academics:{classrooms:0,exams:0},pending_registrations:{total:0},analytics:{attendance_last_30_days:{rate:0},fees:{collected:'0',invoiced:'0'}}};
    case 'fetchParentPortal': return {children:[]};
    case 'fetchCommunicationHub': return {items:[],unread_count:0};
    case 'fetchCollectionSummary': return {today:'0',this_month:'0'};
    case 'fetchFeeInvoiceSummary': return {due:'0',overdue:0};
    case 'fetchProfile': return {id:'row',first_name:'Test',last_name:'User',phone:'',role:'student',profile_photo:null};
    case 'fetchCaptcha': return {id:'fixture',svg:'<svg/>'};
    case 'fetchSubscriptionUsage': return {activeSchools:0,totalSchools:0,schools:[]};
    case 'fetchSupportRequests': return {openCount:0,rows:[]};
    default: return [];
  }
}
function harness(file, offline=false, data={}) {
  const slots=[], effects=[], calls=[], modules=new Map();
  let cursor=0;
  function memo(factory,deps) {
    const i=cursor++, before=slots[i];
    if (!before || !deps || deps.length!==before.deps?.length ||
      deps.some((x,n)=>!Object.is(x,before.deps[n]))) slots[i]={value:factory(),deps};
    return slots[i].value;
  }
  const react={
    useState(initial) {
      const i=cursor++;
      if (!(i in slots)) slots[i]=typeof initial==='function'?initial():initial;
      return [slots[i], next=>{slots[i]=typeof next==='function'?next(slots[i]):next;}];
    },
    useRef:initial=>memo(()=>({current:initial}),[]),
    useMemo:memo, useCallback:(fn,deps)=>memo(()=>fn,deps),
    useEffect:(fn,deps)=>memo(()=>effects.push(fn),deps)
  };
  const element=(type,props,key)=>({type,props,key});
  const routes=[];
  const navigation={navigate:(...args)=>routes.push(args),goBack(){},replace(){}};
  const client={ApiError:class ApiError extends Error {}};
  const exportsInClient=fs.readFileSync(path.join(root,'api/client.ts'),'utf8');
  for (const [,name] of exportsInClient.matchAll(/export (?:async )?function (\w+)/g)) {
    client[name]=async (...args)=>{
      calls.push({name,args});
      if (offline) throw new Error('offline');
      if (typeof data[name]==='function') return data[name](...args);
      return Object.hasOwn(data,name)?data[name]:fixture(name);
    };
  }
  const user=fixture('fetchProfile');
  const external={
    react, 'react/jsx-runtime':{jsx:element,jsxs:element,Fragment:'Fragment'},
    'react-native':new Proxy({StyleSheet:{create:x=>x,hairlineWidth:1},Platform:{OS:'android'},
      useWindowDimensions:()=>({width:390,height:844})},{get:(o,k)=>o[k]??k}),
    '@react-navigation/native':{useNavigation:()=>navigation},
    'expo-constants':{__esModule:true,default:{expoConfig:{version:'1.0.0'}}},
    '@expo/vector-icons':{Ionicons:'Ionicons'},'expo-linear-gradient':{LinearGradient:'LinearGradient'},
    'react-native-safe-area-context':{SafeAreaView:'SafeAreaView'},
    'react-native-svg':{SvgXml:'SvgXml'},'react-native-webview':{__esModule:true,default:'WebView'},'expo-image-picker':{},
    'expo-document-picker':{getDocumentAsync:async()=>({canceled:true})}
  };
  function load(key) {
    if (key==='api/client') return client;
    if (key==='api/config') return {TURNSTILE_SITE_KEY:'fixture'};
    if (key==='auth/AuthContext') return {useAuth:()=>({user,login:client.login,logout:async()=>{},refreshUser:async()=>{}})};
    if (key.endsWith('.png')) return 1;
    if (modules.has(key)) return modules.get(key);
    if (!compiled.has(key)) {
      const base=path.join(root,key);
      const filename=fs.existsSync(base+'.tsx')?base+'.tsx':base+'.ts';
      const js=ts.transpileModule(fs.readFileSync(filename,'utf8'),{fileName:filename,
        compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
      compiled.set(key,new Function('exports','require','fetch',js));
    }
    const mod={};
    modules.set(key,mod);
    compiled.get(key)(mod,id=>{
      if (id.startsWith('.')) return load(path.posix.join(path.posix.dirname(key),id));
      assert.ok(Object.hasOwn(external,id),'Unmocked module '+id);
      return external[id];
    },()=>{throw Error('Live fetch is disabled');});
    return mod;
  }
  const screen=load('screens/'+file).default;
  const props={route:{params:{role:'student',portalSlug:'student'}},navigation,
    portal:load('auth/portals').portalBySlug('student')};
  async function render(){
    cursor=0;
    let output=screen(props);
    if (file==='teacher/TeacherMarksEntryScreen' || file==='examcontroller/ExamControllerResultsScreen'
        || file==='admin/AdminCommunicationScreen') output=output.type(output.props);
    for (const run of effects.splice(0)) run();
    await tick();
    return output;
  }
  return {render,calls,props,routes,portals:load('auth/portals').PORTALS};
}
const screens=fs.readdirSync(path.join(root,'screens'),{recursive:true})
  .filter(f=>f.endsWith('Screen.tsx') || f.endsWith('LoginScreenRoute.tsx'))
  .map(f=>f.replaceAll('\\','/').replace(/\.tsx$/,''));
for (const file of screens) {
  test('shallow mount '+file,async()=>{
    const h=harness(file);
    const initial=await h.render();
    assert.ok(initial?.type,'missing initial screen');
    const ready=await h.render();
    assert.ok(ready?.type,'missing second screen');
    if (ready.props.state) {
      assert.equal(ready.props.state.status,'ready','loader failed on fixtures');
      const before=h.calls.length;
      await ready.props.onRefresh();
      const refreshed=await h.render();
      assert.equal(refreshed.props.refreshing,false);
      assert.equal(refreshed.props.state.status,'ready');
      if (before>0) assert.ok(h.calls.length>before,'refresh should rerun the loader');
    }
    if (!h.calls.length) return;
    const failed=harness(file,true);
    await failed.render();
    const failure=await failed.render();
    assert.ok(failure?.type,'missing offline screen');
    if(failure.props.state) assert.equal(failure.props.state.status,'error');
  });
}

test('older invoice response cannot overwrite the selected filter',async()=>{
  let done;
  const slow=new Promise(resolve=>{ done=resolve; });
  const data={fetchAllFeeInvoices:slow};
  const h=harness('accountant/AccountantInvoicesScreen',false,data);
  const screen=await h.render();
  data.fetchAllFeeInvoices=[{id:'selected',status:'overdue'}];
  nodes(screen).find(n=>n.props.label==='Overdue').props.onPress();
  await h.render();
  done([{id:'stale',status:'paid'}]);
  await tick();
  const loaded=await h.render();
  assert.equal(loaded.props.state.data[0].id,'selected');
});
test('unavailable CAPTCHA keeps sign in disabled and exposes a retry',async()=>{
  const data={fetchCaptcha:null};
  const h=harness('auth/LoginScreen',false,data);
  await h.render();
  const screen=await h.render();
  const refresh=nodes(screen).find(n=>n.props.accessibilityLabel==='Refresh security code');
  assert.ok(refresh);
  const submit=tree=>nodes(tree).find(n=>n.type==='Pressable' &&
    nodes(n.props.children).some(child=>Array.isArray(child.props.children) && child.props.children[0]==='Sign in to '));
  assert.equal(submit(screen).props.disabled,true);
  data.fetchCaptcha={id:'new',svg:'<svg/>'};
  refresh.props.onPress();
  await h.render();
  const recovered=await h.render();
  assert.equal(submit(recovered).props.disabled,false);
  assert.equal(h.calls.filter(c=>c.name==='fetchCaptcha').length,2);
});
test('all dashboard roles have a portal and a unique role slug',()=>{
  const tsSource=fs.readFileSync(path.join(root,'auth/portals.ts'),'utf8');
  const entries=[...tsSource.matchAll(/slug: "([^"]+)", title: "[^"]+", role: "([^"]+)"/g)];
  assert.equal(new Set(entries.map(e=>e[1])).size,8);
  assert.deepEqual(entries.map(e=>e[2]).sort(),['accountant','exam_controller','parent','school_admin','stre_admin','student','super_admin','teacher']);
});

// Exercise event handlers on their shallow element trees. Only simulated records.
function nodes(tree) {
  if (Array.isArray(tree)) return tree.flatMap(nodes);
  if (!tree || !tree.props) return [];
  return [tree,...nodes(tree.props.children)];
}
function labelOf(tree) {
  if (Array.isArray(tree)) return tree.map(labelOf).join('');
  if (typeof tree==='string' || typeof tree==='number') return String(tree);
  return tree?.props ? labelOf(tree.props.children) : '';
}
const inputs=tree=>nodes(tree).filter(n=>n.type==='TextInput').map(n=>n.props);
const button=(tree,label)=>nodes(tree).find(n=>n.type==='Pressable' && labelOf(n)===label)?.props;
async function press(h,tree,label) {
  const action=button(tree,label);
  assert.ok(action,'Missing '+label);
  assert.ok(!action.disabled,'Disabled '+label);
  action.onPress();
  await tick();
  return h.render();
}
const chip=(tree,label)=>nodes(tree).find(n=>n.props.label===label && n.props.onPress).props;
const classrooms=[{id:'c',label:'Class A'}];
const students=[{id:'s',classroom:'c',user:{first_name:'Test',last_name:'Student'}}];
const exams=[{id:'e',name:'Exam A'},{id:'f',name:'Exam B'}];
const schoolData={
  fetchAllClassrooms:classrooms,fetchMyClassrooms:classrooms,fetchMyStudents:students,fetchAllStudents:students,
  fetchMyExams:exams,fetchAllExams:exams,fetchSubjects:[{id:'math',name:'Math'},{id:'art',name:'Art'}],
  fetchMyTeachingAssignments:[{classroom:'c',subject:'math'}],
  fetchMyExamSchedule:[{exam:'e',subject:'math',max_marks:50,pass_marks:15}],
};
for(const file of ['teacher/TeacherAttendanceScreen','admin/AdminAttendanceScreen']){
  test(file+' preserves saved attendance and remarks when editing another student',async()=>{
    const roster=[...students,{...students[0],id:'other'}];
    const h=harness(file,false,{
      ...schoolData,fetchMyStudents:roster,fetchAllStudents:roster,
      fetchClassAttendance:[
        {student:'s',status:'absent',remarks:'Sick'},
        {student:'other',status:'present',remarks:'Bus delay'},
      ],
      markAttendance:{saved:1},markAttendanceForClassroom:{saved:1},
    });
    await h.render();
    chip(await h.render(),'Class A').onPress();
    await h.render();
    const tree=await h.render();
    assert.equal(chip(tree,'absent').selected,true);
    nodes(tree).filter(n=>n.props.label==='late')[1].props.onPress();
    await press(h,await h.render(),'Save attendance');
    const writes=h.calls.filter(c=>c.name.startsWith('markAttendance'));
    assert.equal(writes.length,1);
    assert.deepEqual(writes[0].args[0].entries,[{student:'other',status:'late',remarks:'Bus delay'}]);
  });
  test(file+' separates drafts by date and prevents invalid attendance',async()=>{
    const h=harness(file,false,{...schoolData,fetchClassAttendance:[],markAttendance:{saved:1},markAttendanceForClassroom:{saved:1}});
    await h.render();
    chip(await h.render(),'Class A').onPress();
    await h.render();
    let tree=await h.render();
    chip(tree,'absent').onPress();
    assert.equal(chip(await h.render(),'absent').selected,true);
    inputs(tree)[0].onChangeText('2026-02-29');
    await h.render();
    tree=await press(h,await h.render(),'Save attendance');
    assert.equal(chip(tree,'absent').selected,false);
    assert.match(labelOf(tree),/valid attendance date/);
    assert.equal(h.calls.some(c=>c.name.startsWith('markAttendance')),false);
    inputs(tree)[0].onChangeText('2024-02-29');
    await h.render();
    chip(await h.render(),'late').onPress();
    tree=await press(h,await h.render(),'Save attendance');
    assert.match(labelOf(tree),/Saved attendance for 1/);
    assert.deepEqual(h.calls.find(c=>c.name.startsWith('markAttendance')).args[0],{date:'2024-02-29',classroom:'c',entries:[{student:'s',status:'late'}]});
  });
}
for(const file of ['teacher/TeacherMarksEntryScreen','examcontroller/ExamControllerResultsScreen']){
  test(file+' validates marks, distinguishes zero from absence and resets on exam change',async()=>{
    const h=harness(file,false,{...schoolData,submitBulkResults:{saved:1}});
    await h.render();
    for(const label of ['Exam A','Class A','Math'])chip(await h.render(),label).onPress();
    let tree=await h.render();
    assert.equal(nodes(tree).some(n=>n.props.label==='Art'),file.startsWith('examcontroller'));
    for(const value of ['','abc','-2','51']){
      inputs(tree)[0].onChangeText(value);
      tree=await press(h,await h.render(),'Save marks');
      assert.match(labelOf(tree),/allowed range/);
    }
    assert.equal(h.calls.some(c=>c.name==='submitBulkResults'),false);
    inputs(tree)[0].onChangeText('0');
    tree=await press(h,await h.render(),'Save marks');
    assert.deepEqual(h.calls.at(-1).args[0].entries,[{student:'s',marks_obtained:0,is_absent:false}]);
    chip(tree,'Absent').onPress();
    tree=await press(h,await h.render(),'Save marks');
    assert.deepEqual(h.calls.at(-1).args[0].entries,[{student:'s',marks_obtained:null,is_absent:true}]);
    chip(tree,'Exam B').onPress();
    tree=await h.render();
    assert.equal(inputs(tree)[0].value,'');
    assert.equal(chip(tree,'Absent').selected,false);
    assert.doesNotMatch(labelOf(tree),/Saved marks/);
  });
}
test('leave rejects reversed dates, accepts a single day and refreshes the list',async()=>{
  const h=harness('student/StudentLeaveScreen');
  await h.render();
  const fields=inputs(await h.render());
  fields[0].onChangeText('2026-03-12');
  fields[1].onChangeText('2026-03-11');
  fields[2].onChangeText(' Fixture ');
  await press(h,await h.render(),'Submit application');
  assert.equal(h.calls.length,1);
  fields[1].onChangeText('2026-03-12');
  await press(h,await h.render(),'Submit application');
  assert.deepEqual(h.calls[1].args[0],{from_date:'2026-03-12',to_date:'2026-03-12',reason:'Fixture'});
  assert.equal(h.calls.at(-1).name,'fetchMyLeaveRequests');
});
test('homework rejects impossible dates and uses the device calendar day',async()=>{
  const h=harness('teacher/TeacherHomeworkScreen',false,schoolData);
  await h.render();
  for(const label of ['Class A','Math'])chip(await h.render(),label).onPress();
  const fields=inputs(await h.render());
  fields[0].onChangeText(' Test ');
  fields[2].onChangeText('2099-02-31');
  await press(h,await h.render(),'Assign homework');
  assert.equal(h.calls.some(c=>c.name==='createHomework'),false);
  fields[2].onChangeText('2099-02-28');
  await press(h,await h.render(),'Assign homework');
  const row=h.calls.find(c=>c.name==='createHomework').args[0];
  const now=new Date();
  assert.equal(row.assigned_on,[now.getFullYear(),now.getMonth()+1,now.getDate()].map(x=>String(x).padStart(2,'0')).join('-'));
  assert.equal(row.title,'Test');
});
test('accountant can select partial and overdue invoices and cannot exceed the balance',async()=>{
  const h=harness('accountant/AccountantPaymentsScreen',false,{
    fetchAllFeeInvoices:status=>[{id:status,student_name:'Test',invoice_no:status,status,balance:'25.00'}]
  });
  await h.render();
  let tree=await h.render();
  assert.equal(nodes(tree).filter(n=>n.props.label?.includes('25.00')).length,3);
  chip(tree,'Test · partial · ₹25.00').onPress();
  for(const amount of ['-3','NaN','0','26','2.005']){
    inputs(tree)[0].onChangeText(amount);
    tree=await press(h,await h.render(),'Record payment');
  }
  assert.equal(h.calls.some(c=>c.name==='recordFeePayment'),false);
  inputs(tree)[0].onChangeText('10.50');
  await press(h,await h.render(),'Record payment');
  assert.deepEqual(h.calls.find(c=>c.name==='recordFeePayment').args[0],{invoice:'partial',amount:10.5,mode:'cash',reference:''});
});
test('admin message button shows the selected audience and sends that audience',async()=>{
  const h=harness('admin/AdminCommunicationScreen');
  await h.render();
  const tree=await h.render();
  inputs(tree)[0].onChangeText('Title');
  inputs(tree)[1].onChangeText('Body');
  await press(h,tree,'teachers');
  await press(h,await h.render(),'Send to teachers');
  assert.equal(h.calls.find(c=>c.name==='sendCommunication').args[0].audience,'teachers');
});
test('admin can select an outstanding invoice, see the correct ID and submit a valid amount',async()=>{
  const h=harness('admin/AdminFeesScreen',false,{fetchAllFeeInvoices:[
    {id:'paid',status:'paid',balance:'0.00'},{id:'open',status:'partial',balance:'25.00'}
  ]});
  await h.render();
  chip(await h.render(),'invoices').onPress();
  let tree=await h.render();
  assert.equal(nodes(tree).filter(n=>n.type==='Pressable' && labelOf(n)==='Select invoice for payment').length,1);
  tree=await press(h,tree,'Select invoice for payment');
  assert.equal(inputs(tree)[0].value,'open');
  inputs(tree)[1].onChangeText('45');
  tree=await press(h,await h.render(),'Record payment');
  assert.equal(h.calls.some(c=>c.name==='recordFeePayment'),false);
  inputs(tree)[1].onChangeText('25');
  await press(h,await h.render(),'Record payment');
  assert.equal(h.calls.find(c=>c.name==='recordFeePayment').args[0].invoice,'open');
});
test('verification expiry removes the token, shows retry and remounts the challenge',async()=>{
  const h=harness('auth/TurnstileWidget');
  const changes=[];
  h.props.onChange=token=>changes.push(token);
  const view=tree=>nodes(tree).find(n=>n.type==='WebView');
  const start=view(await h.render());
  for(const message of [{type:'token',token:'value'},{type:'expired'}]){
    start.props.onMessage({nativeEvent:{data:JSON.stringify(message)}});
  }
  assert.deepEqual(changes,['value','']);
  const expired=await h.render();
  assert.match(labelOf(expired),/Verification expired/);
  const again=await press(h,expired,'Retry verification');
  assert.notEqual(view(again).key,start.key);
});
test('changing a verified email invalidates the previous OTP and locks submission',async()=>{
  const h=harness('auth/RegistrationScreen',false,{
    fetchRegistrationOptions:school,sendRegistrationOtp:{resend_after:0},verifyRegistrationOtp:'verified'
  });
  inputs(await h.render())[0].onChangeText('TEST');
  let tree=await press(h,await h.render(),'Find');
  inputs(tree)[3].onChangeText('first@example.invalid');
  tree=await press(h,await h.render(),'Send OTP');
  inputs(tree).find(p=>p.maxLength===6).onChangeText('000123');
  tree=await press(h,await h.render(),'Verify');
  tree=await press(h,tree,'Change');
  inputs(tree)[3].onChangeText('second@example.invalid');
  tree=await h.render();
  assert.equal(button(tree,'Submit registration').disabled,true);
  assert.ok(button(tree,'Send OTP'));
  assert.doesNotMatch(labelOf(tree),/Email verified/);
});
test('password changes require matching input and clear the fields on success',async()=>{
  const h=harness('account/ChangePasswordScreen',false,{changePassword:{detail:'Saved'}});
  const fields=inputs(await h.render());
  fields.forEach((field,i)=>field.onChangeText(['current','new fixture','wrong'][i]));
  await press(h,await h.render(),'Update my password');
  assert.equal(h.calls.length,0);
  fields[2].onChangeText('new fixture');
  const tree=await press(h,await h.render(),'Update my password');
  assert.deepEqual(h.calls[0].args,['current','new fixture']);
  assert.deepEqual(inputs(tree).map(f=>f.value),['','','']);
});
test('portal cards open the matching login form and all eight roles submit their own details',async()=>{
  const select=harness('auth/PortalSelectScreen');
  const list=nodes(await select.render()).find(n=>n.type==='FlatList').props;
  assert.equal(list.data.length,8);
  for(const portal of list.data){
    list.renderItem({item:portal}).props.onPress();
    assert.deepEqual(select.routes.at(-1),['Login',{portalSlug:portal.slug}]);
    const h=harness('auth/LoginScreen');
    h.props.portal=portal;
    await h.render();
    let tree=await h.render();
    const signIn='Sign in to '+portal.title.toLowerCase();
    tree=await press(h,tree,signIn);
    assert.match(labelOf(tree),/email and password/);
    const [email,password,captcha,second]=inputs(tree);
    email.onChangeText(' user@example.invalid ');
    password.onChangeText('fixture');
    captcha.onChangeText('abcde');
    assert.equal(!!second,portal.requiresAuthenticatorCode);
    second?.onChangeText('123456');
    tree=await press(h,await h.render(),signIn);
    assert.match(labelOf(tree),/complete the security check/);
    assert.ok(!h.calls.some(c=>c.name==='login'));
    nodes(tree).find(n=>n.type?.name==='TurnstileWidget').props.onChange('fixture-token');
    await press(h,await h.render(),signIn);
    assert.deepEqual(h.calls.map(c=>c.name),['fetchCaptcha','login']);
    assert.deepEqual(h.calls.at(-1).args[0],{
      portalRole:portal.role,email:'user@example.invalid',password:'fixture',captchaId:'fixture',
      captcha:'ABCDE',turnstileToken:'fixture-token',authenticatorCode:second?'123456':undefined
    });
    const link=button(tree,'New here? Register for a '+portal.role+' account');
    assert.equal(!!link,['student','teacher'].includes(portal.role));
    if(link){
      link.onPress();
      assert.deepEqual(h.routes.at(-1),['Register',{role:portal.role}]);
    }
  }
});
test('failed login replaces both challenges and keeps the email',async()=>{
  const h=harness('auth/LoginScreen',false,{login:()=>{throw Error('offline');}});
  await h.render();
  const tree=await h.render();
  inputs(tree).forEach((p,i)=>p.onChangeText(['a@example.invalid','fixture','ABCDE'][i]));
  const widget=t=>nodes(t).find(n=>n.type?.name==='TurnstileWidget');
  widget(tree).props.onChange('token');
  const failed=await press(h,await h.render(),'Sign in to student login');
  assert.match(labelOf(failed),/connection/);
  assert.equal(inputs(failed)[0].value,'a@example.invalid');
  assert.equal(inputs(failed)[2].value,'');
  assert.notEqual(widget(failed).key,widget(tree).key);
  assert.deepEqual(h.calls.map(c=>c.name),['fetchCaptcha','login','fetchCaptcha']);
});
const school=code=>({school:{code,name:'School '+code},
  courses:[{id:code+'1',name:'Math',code:'M'}],academic_years:[{id:code+'2',name:'2026'}]});
for(const role of ['student','teacher']){
  test(role+' registration validates OTP, resets school choices and submits the verified details',async()=>{
    const h=harness('auth/RegistrationScreen',false,{
      fetchRegistrationOptions:school,sendRegistrationOtp:{resend_after:30},
      verifyRegistrationOtp:'verified',submitRegistration:{detail:'Pending approval'}
    });
    h.props.route.params.role=role;
    inputs(await h.render())[0].onChangeText(' first ');
    let tree=await press(h,await h.render(),'Find');
    const course=role==='student'?'Math (M)':'Math';
    chip(tree,course).onPress();
    if(role==='student') chip(tree,'2026').onPress();
    inputs(tree)[0].onChangeText(' next ');
    tree=await press(h,await h.render(),'Find');
    assert.equal(chip(tree,course).selected,false);
    const [schoolInput,first,last,email,password]=inputs(tree);
    assert.equal(schoolInput.value,'NEXT');
    first.onChangeText(' Test ');
    last.onChangeText('User');
    password.onChangeText('fixture password');
    email.onChangeText('bad-email');
    tree=await press(h,await h.render(),'Send OTP');
    assert.match(labelOf(tree),/valid email/);
    email.onChangeText(' TEST@example.invalid ');
    tree=await press(h,await h.render(),'Send OTP');
    assert.equal(button(tree,'Resend OTP in 30s').disabled,true);
    const otp=t=>inputs(t).find(p=>p.maxLength===6);
    otp(tree).onChangeText('abcdef');
    tree=await press(h,await h.render(),'Verify');
    assert.match(labelOf(tree),/6-digit OTP/);
    assert.equal(button(tree,'Submit registration').disabled,true);
    otp(tree).onChangeText('000123');
    tree=await press(h,await h.render(),'Verify');
    assert.match(labelOf(tree),/Email verified/);
    assert.deepEqual(h.calls.slice(2).map(c=>c.args),[['test@example.invalid',role],['test@example.invalid','000123']]);
    if(role==='teacher'){
      tree=await press(h,tree,'Submit registration');
      assert.match(labelOf(tree),/at least one class you can teach/);
    }else{
      chip(tree,'2026').onPress();
    }
    chip(tree,course).onPress();
    tree=await press(h,await h.render(),'Submit registration');
    const req=h.calls.at(-1);
    assert.equal(req.name,'submitRegistration');
    const fields=req.args[0];
    assert.equal(fields.school_code,'NEXT');
    assert.equal(fields.role,role);
    assert.equal(fields.email_token,'verified');
    assert.equal(fields.first_name,'Test');
    assert.equal(fields.email,'test@example.invalid');
    if(role==='teacher') assert.deepEqual(fields.course_ids,['NEXT1']);
    else assert.deepEqual([fields.course_id,fields.academic_year_id],['NEXT1','NEXT2']);
    assert.match(labelOf(tree),/Pending approval/);
    await press(h,tree,'Go to '+role+' sign in');
    assert.deepEqual(h.routes.at(-1),['Login',{portalSlug:role}]);
  });
}
test('selecting paid and refreshing requests paid invoices',async()=>{
  const h=harness('accountant/AccountantInvoicesScreen');
  await h.render();
  const loaded=await h.render();
  const paid=nodes(loaded).find(n=>n.props.label==='Paid');
  assert.ok(paid);
  paid.props.onPress();
  const selected=await h.render();
  assert.ok(nodes(selected).find(n=>n.props.label==='Paid').props.selected);
  assert.equal(h.calls.at(-1).args[0],'paid','Changing the chip should immediately fetch the selected status');
  await selected.props.onRefresh();
  assert.equal(h.calls.at(-1).name,'fetchAllFeeInvoices');
  assert.equal(h.calls.at(-1).args[0],'paid','Paid chip selected but request used the initial filter');
});
for (const scenario of ['no scheduled subjects','all absent','passing marks','failing marks','pending marks']) {
  test('report card: '+scenario,async()=>{
    const schedule={exam:'e',subject:'s',max_marks:100,pass_marks:33};
    const result={exam:'e',subject:'s',is_absent:scenario==='all absent',
      marks_obtained:scenario==='passing marks'?'60':scenario==='failing marks'?'20':null};
    const h=harness('student/StudentReportCardScreen',false,{
      fetchMyExams:[{id:'e',name:'Test Exam',results_published:true}],
      fetchMyExamSchedule:scenario==='no scheduled subjects'?[]:[schedule],
      fetchMyResults:scenario==='pending marks'?[]:[result],
      fetchSubjects:[{id:'s',name:'Test Subject'}]
    });
    await h.render();
    const loaded=await h.render();
    assert.equal(loaded.props.state.status,'ready');
    const exam=nodes(loaded).find(n=>n.key==='e' && n.props.onPress);
    assert.ok(exam,'published exam is selectable');
    exam.props.onPress();
    const sheet=await h.render();
    const verdict=nodes(sheet).find(n=>['Passed','Not passed'].includes(n.props.label))?.props.label;
    if (scenario==='passing marks') assert.equal(verdict,'Passed');
    else if (scenario==='failing marks') assert.equal(verdict,'Not passed');
    else if (scenario==='pending marks') assert.equal(verdict,undefined);
    else assert.notEqual(verdict,'Passed','Shows Passed for '+scenario);
  });
}
