# Chatbot with Intent Matching

A JavaScript chatbot that provides deterministic answers for known FAQs and falls back to safe responses without inventing information.

## Features

- **Intent Matching**: Matches user input to predefined intents using business_info.json
- **Deterministic Responses**: Returns consistent, fact-based answers for known FAQs
- **Safe Fallback**: Acknowledges unknown queries without inventing information
- **No Hallucination**: Never makes up information - only returns known facts or directs to available topics

## Files

- `business_info.json` - Contains business information and FAQ intents with patterns and responses
- `chatbot.js` - Main chatbot implementation with intent matching logic
- `test-chatbot.js` - Comprehensive test suite demonstrating all features

## Usage

### Basic Usage

```javascript
const Chatbot = require('./chatbot');

const chatbot = new Chatbot();

// Ask a question
const result = chatbot.chat('What features do you have?');

console.log(result.response);
// Output: "Our podcast editor offers: automatic silence removal, smart scene detection..."

console.log(`Intent: ${result.intent}`);
console.log(`Confidence: ${result.confidence}`);
console.log(`Source: ${result.source}`); // 'faq' or 'fallback'
```

### Custom Business Info

```javascript
const chatbot = new Chatbot('./path/to/custom_business_info.json');
```

### Response Object

```javascript
{
  response: "The chatbot's answer",
  intent: "matched_intent_name", // or 'unknown' for fallback
  confidence: 0.95, // 0-1 score
  source: "faq" // 'faq', 'fallback', or 'validation'
}
```

## How It Works

### 1. Intent Matching

The chatbot uses pattern matching to identify user intent:

- Normalizes input (lowercase, trim, remove extra spaces)
- Compares against all patterns in business_info.json
- Calculates similarity scores
- Returns best match if confidence > 0.6

### 2. Deterministic Responses

For matched intents, the chatbot returns predefined responses from business_info.json:

- Same question always gets an answer from the same intent
- Responses are selected randomly from available options for that intent
- No AI generation - pure fact-based responses

### 3. Safe Fallback

For unknown queries (confidence < 0.6):

- Acknowledges the question
- Lists available topics it can help with
- **Never invents information**
- Directs user to known FAQ topics

## Adding New Intents

Edit `business_info.json` to add new intents:

```json
{
  "intent": "new_intent_name",
  "patterns": [
    "keyword phrase",
    "alternative phrasing",
    "another variation"
  ],
  "responses": [
    "First possible response",
    "Alternative response"
  ]
}
```

## Testing

Run the test suite:

```bash
node test-chatbot.js
```

Run the simple demo:

```bash
node chatbot.js
```

## Example Interactions

### Known FAQ (Deterministic)

```
User: "What features do you have?"
Bot: "Our podcast editor offers: automatic silence removal, smart scene detection, professional transitions, and cloud-based processing. All editing happens automatically to save you time!"
[Intent: features, Confidence: 0.90, Source: faq]
```

### Unknown Query (Safe Fallback)

```
User: "Can you predict the stock market?"
Bot: "That's an interesting question about 'Can you predict the stock market?'. I can provide information on: features, pricing, how_it_works, upload_format, processing_time, support. Would any of these help?"
[Intent: unknown, Confidence: 0.00, Source: fallback]
```

## Key Principles

1. **No Invention**: The chatbot never makes up information
2. **Deterministic**: Same questions get answers from the same FAQ entry
3. **Transparent**: Always indicates confidence and source
4. **Safe Fallback**: Unknown queries are handled gracefully without hallucination
5. **Easy to Extend**: Add new FAQs by editing business_info.json

## Confidence Threshold

The default confidence threshold is 0.6. Adjust in `chatbot.js`:

```javascript
const CONFIDENCE_THRESHOLD = 0.6; // Change this value
```

Higher threshold = more conservative matching (fewer false positives)
Lower threshold = more lenient matching (more matches, possible false positives)

## Integration Example

```javascript
const Chatbot = require('./chatbot');
const express = require('express');

const app = express();
const chatbot = new Chatbot();

app.post('/chat', express.json(), (req, res) => {
  const userMessage = req.body.message;
  const response = chatbot.chat(userMessage);

  res.json({
    message: response.response,
    metadata: {
      intent: response.intent,
      confidence: response.confidence,
      source: response.source
    }
  });
});

app.listen(3000, () => console.log('Chatbot API running on port 3000'));
```

## License

MIT
