// Contract for additional planners. A provider returns a supported action and roles.
// Execution remains in the local engine.
export const supportedKinds=new Set(['inspect','create','zip','unzip','remember','recall','read','script','diagnose','draft','verify','help']);
export function validatePlan(p){
 if(!p||!supportedKinds.has(p.kind)||!Array.isArray(p.roles)||!p.roles.length)throw Error('Plano inválido.');
 const roles=new Set(['Purple','Blue','Green','Gold','Pink','Orange','Silver','Indigo','Teal','Red']);
 if(p.roles.some(r=>!roles.has(r)))throw Error('Especialidade inválida.');
 return {kind:p.kind,roles:[...p.roles]};
}
