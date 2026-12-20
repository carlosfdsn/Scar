// Contract for additional planners. A provider returns a supported action and roles.
// Execution remains in the local engine.
export const supportedKinds=new Set(['inspect','create','zip','unzip','remember','recall','read','script','diagnose','draft','verify','help','sequence','relate','contradictions','reason','connection']);
export function validatePlan(p){
 if(!p||!supportedKinds.has(p.kind)||!Array.isArray(p.roles)||!p.roles.length)throw Error('Plano inválido.');
 const roles=new Set(['Purple','Blue','Green','Gold','Pink','Orange','Silver','Indigo','Teal','Red']);
 if(p.roles.some(r=>!roles.has(r)))throw Error('Especialidade inválida.');
 if(p.kind==='sequence'){
  if(!Array.isArray(p.steps)||p.steps.length<2||p.steps.length>5||p.steps.some(s=>typeof s!=='string'||!s.trim()))throw Error('Sequência inválida.');
  return {kind:p.kind,roles:[...p.roles],steps:p.steps};
 }
 return {kind:p.kind,roles:[...p.roles]};
}
