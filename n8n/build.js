// node n8n/build.js  ->  n8n/workflow.json (import via n8n: ... menu > Import from file)
const fs = require('node:fs');

const CFG = {
  include: [
    'developer', 'IT developer', 'IT specialist', 'IT website', 'software developer', 'software engineer', 'web developer', 'website developer',
    'full stack', 'frontend', 'backend', 'python', 'javascript', 'react', 'node',
    'QA', 'tester', 'software testing', 'devops', 'data analyst', 'IT support',
    'helpdesk', 'systems administrator', 'cybersecurity',
    'automation', 'n8n', 'Zapier', 'Make.com', 'GPT', 'prompt engineer',
    'chatbot', 'LLM', 'no-code', 'workflow',
    'executive assistant', 'EA',
  ],
  all_of: [['tech VA', 'AI']],
  exclude: [
    'cold caller', 'cold calling', 'sales closer', 'appointment setter', 'lead generation',
    'inside sales', 'video editor', 'bookkeeper', 'graphic designer',
  ],
};

const logic = fs.readFileSync(__dirname + '/logic.js', 'utf8').replace(/^if \(typeof module.*$/m, '');
const code = `// EDIT KEYWORDS HERE (case-insensitive, whole words)
const CFG = ${JSON.stringify(CFG, null, 2)};

${logic}
const store = $getWorkflowStaticData('global'); // persists only while the workflow is ACTIVE
const { seen, toSend } = decide(parse($input.first().json.data), store.seen || null, CFG);
store.seen = seen;
return toSend.map((json) => ({ json }));
`;

const text = '={{ $json.title }}\nRate: {{ $json.rate }}\nPosted: {{ $json.posted }} PHT\n{{ $json.url }}';
const retry = { retryOnFail: true, maxTries: 3, waitBetweenTries: 2000 };

const wf = {
  name: 'OnlineJobs.ph Job Alerts',
  nodes: [
    { id: 'n1', name: 'Every 15 minutes', type: 'n8n-nodes-base.scheduleTrigger', typeVersion: 1.2, position: [0, 0],
      parameters: { rule: { interval: [{ field: 'minutes', minutesInterval: 15 }] } } },
    { id: 'n2', name: 'Fetch listing', type: 'n8n-nodes-base.httpRequest', typeVersion: 4.2, position: [220, 0],
      parameters: {
        url: 'https://www.onlinejobs.ph/jobseekers/jobsearch',
        sendHeaders: true,
        headerParameters: { parameters: [{ name: 'User-Agent', value: 'Mozilla/5.0' }] },
        options: { response: { response: { responseFormat: 'text' } } },
      }, ...retry },
    { id: 'n3', name: 'Parse, filter, dedupe', type: 'n8n-nodes-base.code', typeVersion: 2, position: [440, 0],
      parameters: { mode: 'runOnceForAllItems', jsCode: code } },
    { id: 'n4', name: 'Telegram', type: 'n8n-nodes-base.telegram', typeVersion: 1.2, position: [680, -80],
      parameters: { chatId: 'YOUR_CHAT_ID', text, additionalFields: { appendAttribution: false } }, ...retry },
    { id: 'n5', name: 'Discord', type: 'n8n-nodes-base.discord', typeVersion: 2, position: [680, 80],
      parameters: { authentication: 'webhook', content: text, options: {} }, ...retry },
  ],
  connections: {
    'Every 15 minutes': { main: [[{ node: 'Fetch listing', type: 'main', index: 0 }]] },
    'Fetch listing': { main: [[{ node: 'Parse, filter, dedupe', type: 'main', index: 0 }]] },
    'Parse, filter, dedupe': { main: [[{ node: 'Telegram', type: 'main', index: 0 }, { node: 'Discord', type: 'main', index: 0 }]] },
  },
  settings: { executionOrder: 'v1', timezone: 'Asia/Manila' },
};

fs.writeFileSync(__dirname + '/workflow.json', JSON.stringify(wf, null, 2));
console.log('wrote n8n/workflow.json');
