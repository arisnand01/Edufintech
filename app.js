
const API_BASE = "http://localhost:5000/api";
let token = localStorage.getItem('token');
let role = localStorage.getItem('role');

const el = id => document.getElementById(id);

function setAuth(tk, rl){
  token = tk; role = rl;
  if(tk){
    localStorage.setItem('token', tk);
    localStorage.setItem('role', rl);
    el('loginLink').style.display = 'none';
    el('registerLink').style.display = 'none';
    el('logoutLink').style.display = 'inline';
    el('dashboardLink').style.display = 'inline';
    el('exportExcelBtn').style.display = (rl==='admin' || rl==='bendahara' || rl==='auditor') ? 'inline' : 'none';
    el('exportPdfBtn').style.display = (rl==='admin' || rl==='bendahara' || rl==='auditor') ? 'inline' : 'none';
    el('backupBtn').style.display = (rl==='admin' || rl==='bendahara') ? 'inline' : 'none';
  } else {
    localStorage.removeItem('token'); localStorage.removeItem('role');
    el('loginLink').style.display = 'inline';
    el('registerLink').style.display = 'inline';
    el('logoutLink').style.display = 'none';
    el('dashboardLink').style.display = 'none';
  }
}

document.addEventListener('DOMContentLoaded', ()=>{
  setAuth(token, role);
});

el('getStarted').addEventListener('click', ()=> {
  el('heroSection').style.display = 'none';
  showDashboard();
});

el('loginLink').addEventListener('click', ()=> { showAuth('login'); });
el('registerLink').addEventListener('click', ()=> { showAuth('register'); });
el('logoutLink').addEventListener('click', ()=> { setAuth(null); el('dashboard').style.display='none'; el('heroSection').style.display='block'; });

function showAuth(mode){
  el('auth').style.display = 'block';
  el('heroSection').style.display = 'none';
  el('authTitle').innerText = mode==='login' ? 'Login' : 'Register';
  el('roleSelect').style.display = mode==='register' ? 'block' : 'none';
  el('authForm').onsubmit = async (e)=>{
    e.preventDefault();
    const form = new FormData(e.target);
    const body = {};
    form.forEach((v,k)=> body[k]=v);
    const path = mode==='login' ? '/login' : '/register';
    const res = await fetch(API_BASE+path, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
    const data = await res.json();
    if(res.ok){
      setAuth(data.token, data.role || 'orang_tua');
      el('auth').style.display='none';
      showDashboard();
    } else {
      alert(JSON.stringify(data));
    }
  };
  el('toRegister').onclick = (ev)=>{ ev.preventDefault(); showAuth('register'); };
}

async function showDashboard(){
  el('dashboard').style.display = 'block';
  el('auth').style.display = 'none';
  el('heroSection').style.display = 'none';
  await fetchDashboard();
}

async function fetchDashboard(){
  try{
    const res = await fetch(API_BASE + '/dashboard', {headers: { 'Authorization': 'Bearer '+token }});
    const data = await res.json();
    if(!res.ok){ console.error(data); return; }
    el('balance').innerText = 'Rp ' + data.balance;
    el('income').innerText = 'Rp ' + data.month_income;
    el('expense').innerText = 'Rp ' + data.month_expense;
    renderTx(data.recent || []);
    // enable buttons based on role set during login
    setAuth(token, data.role);
  }catch(err){
    console.error(err);
  }
}

function renderTx(tx){
  const tbody = document.querySelector('#txTable tbody');
  tbody.innerHTML = '';
  tx.forEach(t=>{
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${t.type}</td><td>Rp ${t.amount}</td><td>${t.category}</td><td>${t.created_at}</td>`;
    tbody.appendChild(tr);
  });
}

document.getElementById('incomeForm').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const form = e.target;
  const fd = new FormData(form);
  fd.append('type','income');
  const res = await fetch(API_BASE + '/transactions', {method:'POST', headers:{ 'Authorization': 'Bearer '+token }, body:fd});
  if(res.ok){ alert('Pemasukan tersimpan'); form.reset(); fetchDashboard(); } else { alert('error'); }
});

document.getElementById('expenseForm').addEventListener('submit', async (e)=>{
  e.preventDefault();
  const form = e.target;
  const fd = new FormData(form);
  fd.append('type','expense');
  const res = await fetch(API_BASE + '/transactions', {method:'POST', headers:{ 'Authorization': 'Bearer '+token }, body:fd});
  if(res.ok){ alert('Pengeluaran tersimpan'); form.reset(); fetchDashboard(); } else { alert('error'); }
});

el('exportExcelBtn').addEventListener('click', ()=> {
  window.open(API_BASE + '/export/excel', '_blank', 'noopener');
});
el('exportPdfBtn').addEventListener('click', ()=> {
  window.open(API_BASE + '/export/pdf', '_blank', 'noopener');
});
el('backupBtn').addEventListener('click', async ()=>{
  const to_whatsapp = prompt('Nomor WhatsApp penerima (include whatsapp:+62...) or leave blank to use default env');
  const res = await fetch(API_BASE + '/backup/send', {method:'POST', headers:{ 'Content-Type':'application/json', 'Authorization':'Bearer '+token }, body: JSON.stringify({to_whatsapp})});
  const data = await res.json();
  alert(JSON.stringify(data));
});
