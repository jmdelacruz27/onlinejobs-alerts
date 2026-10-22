const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { parse, matches, decide } = require('./logic.js');

const CFG = { include: ['virtual assistant', 'admin', 'QA', 'operations'],
  all_of: [['tech VA', 'AI']], exclude: ['cold caller', 'appointment setter'] };
const job = (id, title, desc = '') => ({ id, title, rate: '$4/hour', url: `u${id}`, posted: '2026-10-22 14:09', text: `${title} ${desc}` });

test('parse real sample', () => {
  const jobs = parse(fs.readFileSync(__dirname + '/../sample.html', 'utf8'));
  assert.equal(jobs.length, 4);
  assert.deepEqual([jobs[0].id, jobs[0].title, jobs[0].rate, jobs[0].posted, jobs[0].url],
    ['1754319', 'Virtual Assistant', '$4.10/hour', '2026-10-22 14:09',
     'https://www.onlinejobs.ph/jobseekers/job/virtual-assistant-1754319']);
});
test('parse empty page throws', () => assert.throws(() => parse('<html></html>')));

test('include is case-insensitive', () => assert.ok(matches(job('1', 'VIRTUAL ASSISTANT needed'), CFG)));
test('no include, no match', () => assert.ok(!matches(job('1', 'Video Editor'), CFG)));
test('exclude beats include', () => assert.ok(!matches(job('1', 'Admin / Cold Caller'), CFG)));
test('whole word only', () => {
  assert.ok(!matches(job('1', 'Aquarium QAnon'), CFG));
  assert.ok(!matches(job('1', 'Badminton coach'), CFG));
  assert.ok(matches(job('1', 'QA Tester'), CFG));
});
test('all_of needs every word', () => {
  assert.ok(matches(job('1', 'Tech VA', 'uses AI tools'), CFG));
  assert.ok(!matches(job('1', 'Tech VA', 'spreadsheets'), CFG));
  assert.ok(!matches(job('1', 'Video editor', 'AI tools'), CFG));
});

test('first run is baseline: nothing sent, all marked seen', () => {
  const r = decide([job('1', 'Virtual Assistant')], null, CFG);
  assert.deepEqual(r.toSend, []);
  assert.deepEqual(Object.keys(r.seen), ['1']);
});
test('new match is sent once, not again on rerun', () => {
  const r1 = decide([job('2', 'Virtual Assistant')], { 1: 1 }, CFG);
  assert.deepEqual(r1.toSend.map((j) => j.id), ['2']);
  const r2 = decide([job('2', 'Virtual Assistant')], r1.seen, CFG);
  assert.deepEqual(r2.toSend, []);
});
test('non-match is marked seen, not sent', () => {
  const r = decide([job('3', 'Video Editor')], { 1: 1 }, CFG);
  assert.deepEqual(r.toSend, []);
  assert.ok('3' in r.seen);
});
