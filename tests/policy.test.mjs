import test from 'node:test';
import assert from 'node:assert/strict';
import {decide} from '../demo/policy.mjs';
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
