const form=document.getElementById("auth-form");
const tabs=[...document.querySelectorAll(".auth-tab")];
let mode="login";
const csrf=document.querySelector('meta[name="csrf-token"]').content;
function setMode(next){mode=next;tabs.forEach(t=>t.classList.toggle("active",t.dataset.mode===mode));
 document.getElementById("name-wrap").hidden=mode!=="register";
 document.getElementById("invite-wrap").hidden=mode!=="register";
 document.getElementById("auth-title").textContent=mode==="login"?"Welcome back":"Create your account";
 document.getElementById("auth-subtitle").textContent=mode==="login"?"Sign in to continue to your workspace.":"Set up your account and join the team workspace.";
 document.getElementById("auth-submit").innerHTML=mode==="login"?'Sign in <span>→</span>':'Create account <span>→</span>';
 document.getElementById("auth-note").textContent=mode==="login"?"New to ProjectFlow? Create an account to start your team workspace.":"Your teammates can create their own accounts and share this workspace.";
 document.getElementById("password").autocomplete=mode==="login"?"current-password":"new-password";
 document.getElementById("auth-error").textContent="";}
tabs.forEach(t=>t.addEventListener("click",()=>setMode(t.dataset.mode)));
form.addEventListener("submit",async e=>{e.preventDefault();const btn=document.getElementById("auth-submit");const error=document.getElementById("auth-error");btn.disabled=true;error.textContent="";
 const payload={email:document.getElementById("email").value.trim(),password:document.getElementById("password").value};if(mode==="register"){payload.name=document.getElementById("name").value.trim();payload.invite_code=document.getElementById("invite-code").value.trim();}
 try{const response=await fetch(mode==="login"?"/auth/login":"/auth/register",{method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":csrf},body:JSON.stringify(payload)});const data=await response.json();if(!response.ok)throw new Error(data.error||"Unable to continue.");window.location.href=data.redirect||"/";}catch(err){error.textContent=err.message;}finally{btn.disabled=false;}});
