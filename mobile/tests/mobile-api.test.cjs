// Run from mobile with node --test tests/mobile-api.test.cjs
// Only in-memory fixtures. This file never reads .env or calls a live service.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const root = path.resolve(__dirname, '../src');
const source = file => fs.readFileSync(path.join(root, file), 'utf8');
const base = 'https://mobile.example.invalid/fast-api';
const code = new Map();
function load(file, modules, fetch) {
  if (!code.has(file)) code.set(file, ts.transpileModule(source(file), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 }
  }).outputText);
  const exports = {};
  function resolve(key) {
    assert.ok(Object.hasOwn(modules, key), 'Unexpected dependency: ' + key);
    return modules[key];
  }
  new Function('exports', 'require', 'fetch', code.get(file))(exports, resolve, fetch);
  return exports;
}
const portals = load('auth/portals.ts', {});
const sample = { id: 'row', detail: 'test' };
const auth = { user: { id: 'id', role: 'student' }, session: { id: 's' },
  tokens: { access: 'new-a', refresh: 'new-r' } };
const credentials = { email: 'test@example.invalid', password: 'fixture', captchaId: 'challenge',
  captcha: 'dummy', turnstileToken: 'mock', portalRole: 'student' };
function client(...queue) {
  const store = new Map([['oshitech.access_token', 'a'], ['oshitech.refresh_token', 'r']]);
  const calls = [], csrf = [];
  let cookie = '';
  const tokens = load('auth/tokenStorage.ts', { 'expo-secure-store': {
    getItemAsync: async k => store.get(k) ?? null, setItemAsync: async (k,v) => store.set(k,v),
    deleteItemAsync: async k => store.delete(k)
  }});
  const jar = load('api/cookieJar.ts', { 'react-native-nitro-cookies': { __esModule: true, default: {
    getFromResponseList: async url => { csrf.push(url); return [{ name: 'csrftoken', value: 'csrf' }]; },
    setManySync: (_, values) => { cookie = values[0].value; },
    getSync: () => cookie ? { csrftoken: { value: cookie } } : {},
    getCookieHeaderSync: () => 'csrftoken=' + cookie,
    setFromResponseSync: (_, value) => { cookie = value.split(';')[0].split('=')[1]; }
  }}});
  const api = load('api/client.ts', { './config': { API_BASE_URL: base },
    './cookieJar': jar, '../auth/tokenStorage': tokens }, async (url, init) => {
    calls.push({ url, method: init.method || 'GET', headers: new Headers(init.headers),
      body: init.body, signal: init.signal });
    assert.ok(queue.length, 'Unexpected request: ' + url);
    const next = await queue.shift();
    if (next instanceof Error) throw next;
    const [status, value, headers] = next;
    return new Response(value == null ? null : JSON.stringify(value), { status, headers });
  });
  return { api, calls, store, csrf, tokens };
}

// Independent expectations for the mobile request paths and HTTP verbs.
// An optional integer is the expected page size. :id is represented by "row".
const matrix = `
fetchCaptcha GET auth/captcha
fetchRegistrationOptions GET auth/registration-options
sendRegistrationOtp POST auth/registration-otp/send
verifyRegistrationOtp POST auth/registration-otp/verify
submitRegistration POST auth/register
login POST auth/login
refreshSession POST auth/refresh
logout POST auth/logout
fetchCurrentUser GET auth/me
fetchProfile GET auth/profile
updateProfile PATCH auth/profile
changePassword POST auth/change-password
fetchParentPortal GET parent-portal
fetchMyAttendanceSummary GET attendance/summary
fetchMyAttendance GET attendance 200
fetchClassAttendance GET attendance 200
fetchMyHomework GET homework 100
fetchMyTimetable GET timetable 100
fetchMyFeeInvoices GET fee-invoices 100
fetchMyExams GET exams/exams 50
fetchMyExamSchedule GET exams/schedules 100
fetchMyResults GET exams/results 200
fetchMyAdmitCards GET exams/admit-cards 50
fetchMyNotices GET notices 50
fetchMyIdCards GET id-cards 10
fetchMyLeaveRequests GET leave-requests 50
createLeaveRequest POST leave-requests
fetchCourses GET academics/courses 200
fetchSubjects GET academics/subjects 200
fetchMyClassrooms GET academics/classrooms 200
fetchMyTeachingAssignments GET academics/teaching-assignments 200
fetchMyStudents GET students 200
markAttendance POST attendance/mark
createHomework POST homework
submitSingleResult POST exams/results
updateResult PATCH exams/results/row
submitBulkResults POST exams/results/bulk
fetchAdminOverview GET admin-overview
fetchAllTeachers GET teachers 200
createTeacher POST teachers
updateTeacher PATCH teachers/row
fetchAllStudents GET students 200
createStudent POST students
updateStudent PATCH students/row
createAcademicYear POST academics/academic-years
fetchAcademicYears GET academics/academic-years 200
createCourse POST academics/courses
createSubject POST academics/subjects
createClassroom POST academics/classrooms
createTeachingAssignment POST academics/teaching-assignments
fetchAllClassrooms GET academics/classrooms 200
fetchAllAssignments GET academics/teaching-assignments 200
fetchFeeStructures GET fee-structures 100
createFeeStructure POST fee-structures
generateInvoicesForStructure POST fee-structures/row/generate-invoices
fetchAllFeeInvoices GET fee-invoices 200
fetchFeeInvoiceSummary GET fee-invoices/summary
fetchAllFeePayments GET fee-payments 200
recordFeePayment POST fee-payments
fetchCollectionSummary GET fee-payments/collection
createExam POST exams/exams
fetchAllExams GET exams/exams 50
createExamSchedule POST exams/schedules
publishExamResults POST exams/exams/row/publish-results
unlockExamResults POST exams/exams/row/unlock-results
generateAdmitCards POST exams/exams/row/generate-admit-cards
createNotice POST notices
fetchAllNotices GET notices 50
markAttendanceForClassroom POST attendance/mark
fetchAllIdCards GET id-cards 200
reissueIdCard POST id-cards/row/reissue
revokeIdCard POST id-cards/row/revoke
fetchAllAdmitCards GET exams/admit-cards 200
revokeAdmitCard POST exams/admit-cards/row/revoke
fetchLibraryBooks GET library-books 200
createLibraryBook POST library-books
fetchLibraryLoans GET library-loans 200
createLibraryLoan POST library-loans
returnLibraryLoan POST library-loans/row/return_book
fetchCommunicationHub GET communication
sendCommunication POST communication
markCommunicationRead POST communication/row/read
fetchMyTeacherRatings GET teachers/my-ratings
submitTeacherRating POST teachers/my-ratings
fetchAllTeacherRatings GET teachers/ratings 200
fetchMyChildrenTeachers GET teachers/my-children-teachers
fetchMyAppointments GET parent-teacher-appointments 100
createAppointment POST parent-teacher-appointments
cancelAppointment PATCH parent-teacher-appointments/row
updateExamStatus PATCH exams/exams/row
fetchAuditLogs GET audit-logs 100
fetchSecurityEvents GET security-events
fetchSecurityAlerts GET security-events/alerts
acknowledgeSecurityAlert POST security-events/alerts/row/acknowledge
fetchSupportRequests GET support-requests 100
fetchSupportMessages GET support-requests/row/messages
postSupportMessage POST support-requests/row/messages
updateSupportRequestStatus PATCH support-requests/row
fetchParentLinks GET parent-links 200
createParentLink POST parent-links
deleteParentLink DELETE parent-links/row
fetchPromotionBatches GET students/promotions
promoteStudents POST students/promote
undoPromotion POST students/undo-promotion
fetchSchools GET schools 200
createAccountantStaff POST schools/row/create-accountant
importStudentsFile POST students/import
fetchImportStatus GET students/import-status
fetchSubscriptionCatalog GET subscriptions/catalog
fetchSubscriptionUsage GET subscriptions/usage
fetchStudentRecord GET students/row/records
saveStudentDocument POST students/row/records/document
recordStudentWithdrawal POST students/row/records/withdrawal
issueStudentCertificate POST students/row/records/certificate
fetchScheduledReports GET scheduled-reports 100
createScheduledReport POST scheduled-reports
updateScheduledReport PATCH scheduled-reports/row
deleteScheduledReport DELETE scheduled-reports/row
fetchStreExams GET stre/admin/exams 100
createStreExam POST stre/admin/exams
updateStreExam PATCH stre/admin/exams/row
fetchStreDashboard GET stre/admin/dashboard
fetchStreRegistrations GET stre/admin/registrations 100
fetchStreRegistrationStats GET stre/admin/registrations/stats
markStreRegistrationPaid POST stre/admin/registrations/row/mark-paid
cancelStreRegistration POST stre/admin/registrations/row/cancel
issueStreAdmitCard POST stre/admin/registrations/row/issue-admit-card
sendStreAdmitCard POST stre/admin/registrations/row/send-admit-card
generateStreAdmitCards POST stre/admin/registrations/generate-admit-cards
fetchStreSupportTickets GET stre/admin/support 100
updateStreSupportTicket PATCH stre/admin/support/row
fetchStreNotices GET stre/admin/notices 100
createStreNotice POST stre/admin/notices
deleteStreNotice DELETE stre/admin/notices/row
fetchStreResults GET stre/admin/results
saveStreResults POST stre/admin/results/save
publishStreResults POST stre/admin/results/publish
`.trim().split('\n').map(line => line.trim().split(' '));
const email = credentials.email;
const special = {
  login: [credentials], changePassword: ['old','new'], fetchRegistrationOptions: ['A & B'],
  sendRegistrationOtp: [email,'student'], verifyRegistrationOtp: [email,'000000'],
  submitRegistration: [{ email, role: 'teacher', course_ids: ['1','2'] }],
  updateProfile: [{ firstName: 'A', lastName: 'B', phone: '000', isPublic: false }],
  fetchAllFeeInvoices: ['paid'],
  fetchClassAttendance: ['class-1', '2026-12-29'],
  cancelAppointment: ['row'],
  updateExamStatus: ['row','active'],
  acknowledgeSecurityAlert: ['row','a note'],
  fetchSupportMessages: ['row'],
  postSupportMessage: ['row','a message'],
  updateSupportRequestStatus: ['row','open'],
  deleteParentLink: ['row'],
  undoPromotion: ['batch-1'],
  fetchStudentRecord: ['row'],
  saveStudentDocument: ['row', { kind: 'other', reference: 'x', verified: true }],
  recordStudentWithdrawal: ['row', { left_on: '2026-01-01', reason: 'left' }],
  issueStudentCertificate: ['row','bonafide'],
  createAccountantStaff: ['row', { email: 'a@example.invalid', first_name: 'A', password: 'pw' }],
  importStudentsFile: ['file:///x.csv','x.csv','text/csv',true],
  fetchImportStatus: ['job-1'],
  updateScheduledReport: ['row', { is_active: true }],
  deleteScheduledReport: ['row'],
  fetchStreRegistrationStats: ['exam-1'],
  markStreRegistrationPaid: ['row','ref-1'],
  cancelStreRegistration: ['row','a note'],
  issueStreAdmitCard: ['row', true],
  sendStreAdmitCard: ['row'],
  generateStreAdmitCards: ['exam-1', true],
  updateStreSupportTicket: ['row', { status: 'open' }],
  deleteStreNotice: ['row'],
  fetchStreResults: ['exam-1'],
  saveStreResults: ['exam-1', [{ roll_no: '1', marks: 10 }]],
  publishStreResults: ['exam-1', true, true],
  createStreNotice: [{ title: 'T', body: 'B' }]
};
const noBody = new Set(['generateInvoicesForStructure','publishExamResults','unlockExamResults',
  'generateAdmitCards','reissueIdCard','revokeIdCard','revokeAdmitCard','returnLibraryLoan',
  'sendStreAdmitCard','deleteParentLink','deleteScheduledReport','deleteStreNotice']);
test('all endpoint exports have explicit request cases', () => {
  const exports = Object.keys(client().api).filter(k => !['ApiError','authImageSource','apiFetch'].includes(k));
  assert.deepEqual(exports.sort(), matrix.map(row => row[0]).sort());
});
for (const [name, verb, route, size] of matrix) {
  const args = special[name] ?? (route.includes('/row') ? ['row',sample] : verb === 'GET' ? [] : [sample]);
  const query = name === 'fetchRegistrationOptions' ? '?school_code=A%20%26%20B' :
    name === 'fetchClassAttendance' ? '?classroom=class-1&date=2026-12-29&page=1&page_size=200' :
    name === 'fetchStreRegistrationStats' ? '?exam=exam-1' :
    name === 'fetchStreResults' ? '?exam=exam-1' :
    name === 'fetchImportStatus' ? '?job=job-1' :
    name === 'importStudentsFile' ? '?dry_run=true' :
    size ? '?page_size=' + size + (name === 'fetchAllFeeInvoices' ? '&status_filter=paid' : '') : '';
  const url = base + '/api/v1/' + route + '/' + query;
  const isCsrf = ['login', 'refreshSession', 'logout'].includes(name);
  const isPublic = ['fetchCaptcha','fetchRegistrationOptions','sendRegistrationOtp',
    'verifyRegistrationOtp','submitRegistration'].includes(name);
  test(name + ' ' + verb + ' ' + route + ' success', async () => {
    const payload = name === 'fetchSupportRequests' ? { results:[sample], open_count:1 } :
      size ? { count:1, results:[sample], next:null } :
      isCsrf ? auth : name === 'verifyRegistrationOtp' ? { email_token: 'verified' } :
      name === 'fetchCaptcha' ? { id:'challenge', svg:'<svg/>' } :
      ['fetchSecurityEvents','fetchSecurityAlerts'].includes(name) ? { results:[sample] } :
      name === 'fetchSubscriptionCatalog' ? { plans:[sample] } :
      name === 'fetchSubscriptionUsage' ? { schools:[sample], total_schools:1, active_schools:1 } :
      ['fetchMyAttendanceSummary','fetchMyTeacherRatings'].includes(name) ? [sample] : sample;
    const { api, calls, csrf, tokens } = client([200,payload]);
    const result = await api[name](...args);
    assert.equal(calls.length,1);
    const req = calls[0];
    assert.equal(req.url,url);
    assert.equal(req.method,verb);
    assert.equal(req.headers.get('X-Client'),'mobile');
    assert.ok(req.signal instanceof AbortSignal);
    assert.equal(req.headers.get('Authorization'), isPublic || isCsrf ? null : 'Bearer a');
    if (isCsrf) {
      assert.deepEqual(csrf,[base + '/api/v1/auth/csrf/']);
      assert.equal(req.headers.get('X-CSRFToken'),'csrf');
      assert.equal(req.headers.get('Cookie'),'csrftoken=csrf');
    }
    if (verb === 'GET' || noBody.has(name)) assert.equal(req.body,undefined);
    else if (['submitRegistration','updateProfile','createAccountantStaff','createStreNotice','importStudentsFile'].includes(name)) {
      assert.ok(req.body instanceof FormData);
      assert.equal(req.headers.get('content-type'),null);
      assert.deepEqual(Object.fromEntries(req.body), name === 'submitRegistration' ?
        { email, role:'teacher', 'course_ids[0]':'1', 'course_ids[1]':'2' } : name === 'updateProfile' ?
        { first_name:'A', last_name:'B', phone:'000', is_public:'false' } : name === 'createAccountantStaff' ?
        { email:'a@example.invalid', first_name:'A', last_name:'', phone:'', password:'pw' } : name === 'createStreNotice' ?
        { title:'T', body:'B' } :
        { file:'[object Object]' });
    } else {
      assert.equal(req.headers.get('content-type'),'application/json');
      const expected = { login: { email, password:'fixture', portal_role:'student', captcha_id:'challenge',
        captcha:'dummy', turnstile_token:'mock', authenticator_code:'' }, refreshSession:{refresh:'r'},
        logout:{}, changePassword:{current_password:'old',new_password:'new'},
        verifyRegistrationOtp:{email,code:'000000'}, sendRegistrationOtp:{email,role:'student'},
        markCommunicationRead:{},
        cancelAppointment:{status:'cancelled'},
        updateExamStatus:{status:'active'},
        acknowledgeSecurityAlert:{note:'a note'},
        postSupportMessage:{body:'a message'},
        updateSupportRequestStatus:{status:'open'},
        undoPromotion:{batch:'batch-1'},
        saveStudentDocument:{kind:'other',reference:'x',verified:true},
        recordStudentWithdrawal:{left_on:'2026-01-01',reason:'left'},
        issueStudentCertificate:{kind:'bonafide'},
        updateScheduledReport:{is_active:true},
        markStreRegistrationPaid:{reference:'ref-1'},
        cancelStreRegistration:{note:'a note'},
        issueStreAdmitCard:{send:true},
        generateStreAdmitCards:{exam:'exam-1',send:true},
        updateStreSupportTicket:{status:'open'},
        saveStreResults:{exam:'exam-1',rows:[{roll_no:'1',marks:10}]},
        publishStreResults:{exam:'exam-1',publish:true,email:true} };
      assert.deepEqual(JSON.parse(req.body),expected[name] ?? sample);
    }
    if (name === 'logout') assert.equal(await tokens.getAccessToken(),null);
    else if (name === 'login' || name === 'refreshSession') {
      assert.equal(await tokens.getAccessToken(),'new-a');
      assert.equal(await tokens.getRefreshToken(),'new-r');
      assert.deepEqual(result,name === 'login' ? {user:auth.user,session:auth.session} : 'new-a');
    } else if (['deleteParentLink','deleteScheduledReport','deleteStreNotice'].includes(name)) assert.equal(result,undefined);
    else if (['fetchSecurityEvents','fetchSecurityAlerts'].includes(name)) assert.deepEqual(result,[sample]);
    else if (name === 'fetchSupportRequests') assert.deepEqual(result,{ rows:[sample], openCount:1 });
    else if (name === 'fetchSubscriptionCatalog') assert.deepEqual(result,[sample]);
    else if (name === 'fetchSubscriptionUsage') assert.deepEqual(result,{ schools:[sample], totalSchools:1, activeSchools:1 });
    else assert.deepEqual(result, size ? [sample] : name === 'verifyRegistrationOtp' ? 'verified' : payload);
  });
  test(name + ' rejection', async () => {
    const {api,store,calls} = client([403,{detail:'denied'}]);
    const work = api[name](...args);
    if (name === 'logout') await work;
    else if (['fetchCurrentUser','refreshSession'].includes(name)) assert.equal(await work,null);
    else await assert.rejects(work,e => e instanceof api.ApiError && e.status===403 && e.body.detail==='denied');
    assert.equal(calls.length,1);
    if (name==='logout' || name==='refreshSession') assert.equal(store.size,0);
  });
}

for (const portal of portals.PORTALS) {
  test('login mapping for ' + portal.role, async () => {
    const { api, calls } = client([200, { ...auth, user: {role:portal.role} }]);
    const result = await api.login({ ...credentials, portalRole:portal.role,
      authenticatorCode:portal.requiresAuthenticatorCode ? '000000' : undefined });
    assert.equal(portals.portalBySlug(portal.slug).role, result.user.role);
    const body = JSON.parse(calls[0].body);
    assert.equal(body.portal_role,portal.role);
    assert.equal(body.authenticator_code, ['school_admin','super_admin'].includes(portal.role) ? '000000' : '');
  });
}
test('a portal is required before attempting to sign in',async()=>{
  const {api,calls}=client();
  await assert.rejects(api.login({...credentials,portalRole:undefined}),e=>e.status===400);
  assert.equal(calls.length,0);
});
for (const selected of portals.PORTALS) {
  for (const account of portals.PORTALS) {
    if (account.role===selected.role) continue;
    test(account.role+' cannot enter the '+selected.role+' portal',async()=>{
      const {api,store,calls}=client([200,{...auth,user:{...auth.user,role:account.role}}],[204,null]);
      await assert.rejects(api.login({...credentials,portalRole:selected.role}),e=>e.status===403);
      assert.equal(store.size,0);
      assert.ok(calls.at(-1).url.endsWith('/auth/logout/'));
    });
  }
}
test('401 refreshes once and retries with the new token', async () => {
  const {api,calls} = client([401,{}],[200,auth],[200,sample]);
  assert.deepEqual(await api.fetchProfile(),sample);
  assert.deepEqual(calls.map(r=>r.headers.get('authorization')),['Bearer a',null,'Bearer new-a']);
  assert.equal(calls[0].url,calls[2].url);
  assert.ok(calls[1].url.endsWith('/auth/refresh/'));
});
test('a second 401 stops the retry loop', async () => {
  const {api,calls} = client([401,{}],[200,auth],[401,{}]);
  await assert.rejects(api.fetchProfile(),e=>e.status===401);
  assert.equal(calls.length,3);
});
test('parallel 401 responses share one token renewal', async () => {
  const {api,calls}=client([401,{}],[401,{}],[200,auth],[200,sample],[200,sample]);
  assert.deepEqual(await Promise.all([api.fetchProfile(),api.fetchProfile()]),[sample,sample]);
  assert.equal(calls.filter(c=>c.url.endsWith('/auth/refresh/')).length,1);
  assert.deepEqual(calls.slice(-2).map(c=>c.headers.get('authorization')),['Bearer new-a','Bearer new-a']);
});
test('a delayed 401 reuses the access token renewed by another request', async () => {
  let release;
  const slow=new Promise(resolve=>{release=resolve;});
  const {api,calls}=client(slow,[401,{}],[200,auth],[200,sample],[200,sample]);
  const first=api.fetchProfile();
  await new Promise(resolve=>setImmediate(resolve));
  await api.fetchProfile();
  release([401,{}]);
  assert.deepEqual(await first,sample);
  assert.equal(calls.length,5);
});
test('a late refresh cannot restore a logged-out session',async()=>{
  let release;
  const {api,store}=client(new Promise(resolve=>{release=resolve;}),[204,null]);
  const result=api.refreshSession();
  await new Promise(resolve=>setImmediate(resolve));
  await api.logout();
  release([200,auth]);
  assert.equal(await result,null);
  assert.equal(store.size,0);
});
test('temporary failures preserve stored sessions',async()=>{
  for(const name of ['refreshSession','fetchCurrentUser']) {
    const {api,tokens}=client([503,{}]);
    await assert.rejects(api[name](),e=>e.status===503);
    assert.equal(await tokens.getRefreshToken(),'r');
  }
});
test('incomplete sign-in responses cannot open a dashboard',async()=>{
  for(const result of [null,{}, {user:auth.user}, {...auth,tokens:{access:'a'}}]) {
    const {api,store}=client([200,result]);
    store.clear();
    await assert.rejects(api.login(credentials),e=>e.status===502);
    assert.equal(store.size,0);
  }
});
test('external photos get no session headers',async()=>{
  const {api}=client();
  const uri='https://cdn.example.invalid/photo';
  assert.deepEqual(await api.authImageSource(uri),{uri,headers:{}});
});
test('no stored refresh token makes no request', async () => {
  const {api,calls,store} = client();
  store.clear();
  assert.equal(await api.refreshSession(),null);
  assert.equal(calls.length,0);
});
test('logout clears local tokens offline', async () => {
  const {api,store} = client(new Error('offline'));
  await api.logout();
  assert.equal(store.size,0);
});
test('cookie rotation is used for next auth request', async () => {
  const {api,calls,csrf} = client([200,auth,{'set-cookie':'csrftoken=next; Path=/'}],[204,null]);
  await api.login(credentials);
  await api.logout();
  assert.equal(csrf.length,1);
  assert.equal(calls[1].headers.get('X-CSRFToken'),'next');
});
test('protected profile photo on app origin', async () => {
  const {api} = client();
  const result = await api.authImageSource('/photo');
  assert.equal(result.uri,base+'/photo');
  assert.equal(result.headers.Authorization,'Bearer a');
});
test('network error on CAPTCHA is surfaced', async () => {
  const {api} = client(new TypeError('offline'));
  await assert.rejects(api.fetchCaptcha(), /offline/);
});
test('rejected sign-in does not create a session', async () => {
  const {api,store} = client([401,{detail:'Invalid email or password.'}]);
  store.clear();
  await assert.rejects(api.login(credentials),e=>e.status===401);
  assert.equal(store.size,0);
});
test('navigation targets exist in each role stack', () => {
  const nav = source('navigation/RootNavigator.tsx');
  const screens = [...nav.matchAll(/<(\w+)Stack\.Screen\s+name="([^"]+)"/g)];
  const roles = {student:'Student',teacher:'Teacher',admin:'Admin',accountant:'Accountant',examcontroller:'ExamController',parent:'Parent',streadmin:'StreAdmin',auth:'Auth'};
  let checked = 0;
  for (const [dir,stack] of Object.entries(roles)) {
    const registered = new Set(screens.filter(s=>s[1]===stack).map(s=>s[2]));
    assert.ok(registered.size,stack);
    for (const f of fs.readdirSync(path.join(root,'screens',dir)).filter(f=>f.endsWith('.tsx'))) {
      const code = source('screens/'+dir+'/'+f);
      for (const match of code.matchAll(/(?:\.navigate\(\s*|screen:\s*)"([A-Za-z]+)"/g)) {
        assert.ok(registered.has(match[1]),f + ' → ' + match[1]);
        checked++;
      }
    }
  }
  assert.ok(checked>30);
  console.log('Static navigation checks:',checked,'targets,',screens.length,'stack registrations.');
});
