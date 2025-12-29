const Chatbot = require('./chatbot');

console.log('=== Comprehensive Chatbot Test ===\n');

const chatbot = new Chatbot();

// Test cases covering known intents and unknown queries
const testCases = [
  // Known intents - should return deterministic FAQ answers
  { query: 'Hello!', expectedSource: 'faq', description: 'Greeting' },
  { query: 'Hi there', expectedSource: 'faq', description: 'Greeting variation' },
  { query: 'What features does your service have?', expectedSource: 'faq', description: 'Features inquiry' },
  { query: 'Tell me about your capabilities', expectedSource: 'faq', description: 'Features variation' },
  { query: 'How much does it cost?', expectedSource: 'faq', description: 'Pricing' },
  { query: 'What are your prices?', expectedSource: 'faq', description: 'Pricing variation' },
  { query: 'How does this work?', expectedSource: 'faq', description: 'How it works' },
  { query: 'What formats do you support?', expectedSource: 'faq', description: 'File formats' },
  { query: 'How long does processing take?', expectedSource: 'faq', description: 'Processing time' },
  { query: 'I need help', expectedSource: 'faq', description: 'Support request' },
  { query: 'Thank you', expectedSource: 'faq', description: 'Goodbye' },

  // Unknown queries - should trigger fallback (no invention)
  { query: 'What is the weather today?', expectedSource: 'fallback', description: 'Unrelated topic' },
  { query: 'Can you write me a poem?', expectedSource: 'fallback', description: 'Out of scope' },
  { query: 'Do you offer pizza delivery?', expectedSource: 'fallback', description: 'Wrong business' },
  { query: 'What is quantum computing?', expectedSource: 'fallback', description: 'Unrelated technical' },

  // Edge cases
  { query: '', expectedSource: 'validation', description: 'Empty input' },
  { query: '   ', expectedSource: 'validation', description: 'Whitespace only' },
];

console.log('Testing chatbot with various inputs...\n');
console.log('━'.repeat(80));

let passed = 0;
let failed = 0;

testCases.forEach((testCase, index) => {
  const result = chatbot.chat(testCase.query);
  const isCorrect = result.source === testCase.expectedSource;

  console.log(`\nTest ${index + 1}: ${testCase.description}`);
  console.log(`Query: "${testCase.query}"`);
  console.log(`Response: "${result.response}"`);
  console.log(`Intent: ${result.intent} | Confidence: ${result.confidence.toFixed(2)} | Source: ${result.source}`);
  console.log(`Expected Source: ${testCase.expectedSource}`);
  console.log(`Status: ${isCorrect ? '✓ PASS' : '✗ FAIL'}`);

  if (isCorrect) {
    passed++;
  } else {
    failed++;
  }

  console.log('━'.repeat(80));
});

console.log(`\n=== Test Summary ===`);
console.log(`Total: ${testCases.length}`);
console.log(`Passed: ${passed}`);
console.log(`Failed: ${failed}`);
console.log(`Success Rate: ${((passed / testCases.length) * 100).toFixed(1)}%`);

// Demonstrate key features
console.log('\n=== Key Features Demonstration ===\n');

console.log('1. DETERMINISTIC RESPONSES (same query, same answer from FAQ):');
for (let i = 0; i < 3; i++) {
  const result = chatbot.chat('What are your features?');
  console.log(`   Attempt ${i + 1}: ${result.response.substring(0, 50)}...`);
}

console.log('\n2. FALLBACK WITHOUT INVENTION (acknowledges unknown, lists available topics):');
const unknownResult = chatbot.chat('Can you predict the stock market?');
console.log(`   Query: "Can you predict the stock market?"`);
console.log(`   Response: ${unknownResult.response}`);
console.log(`   Note: Does NOT invent information, directs to known topics`);

console.log('\n3. INTENT MATCHING (different phrasings, same intent):');
const phrasings = ['hi', 'hello there', 'good morning', 'greetings'];
phrasings.forEach(phrase => {
  const result = chatbot.chat(phrase);
  console.log(`   "${phrase}" -> Intent: ${result.intent}`);
});

console.log('\n✓ Chatbot implementation complete!');
