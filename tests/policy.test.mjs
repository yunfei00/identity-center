import test from 'node:test';
import assert from 'node:assert/strict';
import {decide,confirmManagement} from '../demo/policy.mjs';
const claims = {typ:'Bearer',sub:'u01',azp:'catalog',resource_access:{catalog:{roles:['manager']},records:{roles:['access']}}};
for (const [name,input,app,action,status] of [
  ['manager can read',claims,'catalog','read',200],
  ['manager can manage',claims,'catalog','manage',200],
  ['a different authorized party is denied',claims,'records','read',401],
  ['local permission', {...claims,azp:'records'},'records','read',200],
  ['manager is scoped to one application',{...claims,azp:'records'},'records','manage',403],
  ['missing grant',{...claims,resource_access:{}},'catalog','read',403],
  ['missing identity',{...claims,sub:''},'catalog','read',401],
  ['no ID token as access token',{...claims,typ:'ID'},'catalog','read',401],
  ['unknown operation',claims,'catalog','archive',403],
  ['invalid role shape',{...claims,resource_access:{catalog:{roles:'manager'}}},'catalog','manage',403]
]) test(name,()=>assert.equal(decide(input,app,action),status));

const valid = {...claims,exp:Math.floor(Date.now()/1000)+300};
for (const [name,sub,live_roles,expected] of [
  ['fresh role','u01',['manager'],200],
  ['withdrawn role','u01',['access'],403],
  ['missing role','u01',undefined,403],
  ['malformed role','u01','manager',403],
  ['different subject','u02',['manager'],401]
]) test(name,async()=>{
  const query=async()=>({status:200,json:async()=>({sub,live_roles})});
  assert.equal(await confirmManagement(valid,'catalog',query),expected);
});
test('provider unavailable fails closed',async()=>{
  assert.equal(await confirmManagement(valid,'catalog',async()=>{throw Error();}),503);
});
test('a live response cannot override a local denial',async()=>{
  let calls=0;
  assert.equal(await confirmManagement({...valid,resource_access:{}},'catalog',()=>{calls++;}),403);
  assert.equal(calls,0);
});
