const fs = require('fs');
const path = require('path');

/**
 * Chatbot with intent matching and deterministic responses
 * - Matches user input to known intents from business_info.json
 * - Returns deterministic answers for FAQs
 * - Falls back to rephrasing without inventing information
 */
class Chatbot {
  constructor(businessInfoPath = './business_info.json') {
    this.businessInfo = this.loadBusinessInfo(businessInfoPath);
    this.intents = this.businessInfo.intents || [];
  }

  /**
   * Load business information from JSON file
   */
  loadBusinessInfo(filePath) {
    try {
      const fullPath = path.resolve(filePath);
      const data = fs.readFileSync(fullPath, 'utf8');
      return JSON.parse(data);
    } catch (error) {
      console.error('Error loading business_info.json:', error.message);
      return { intents: [] };
    }
  }

  /**
   * Normalize text for matching: lowercase, trim, remove extra spaces
   */
  normalizeText(text) {
    return text.toLowerCase().trim().replace(/\s+/g, ' ');
  }

  /**
   * Calculate simple similarity score between user input and pattern
   * Returns score between 0 and 1
   */
  calculateSimilarity(userInput, pattern) {
    const normalizedInput = this.normalizeText(userInput);
    const normalizedPattern = this.normalizeText(pattern);

    // Exact match
    if (normalizedInput === normalizedPattern) {
      return 1.0;
    }

    // Pattern contained in input (exact substring)
    if (normalizedInput.includes(normalizedPattern)) {
      return 0.9;
    }

    // Check word overlap with stricter matching
    const inputWords = normalizedInput.split(' ').filter(w => w.length > 0);
    const patternWords = normalizedPattern.split(' ').filter(w => w.length > 0);

    // Count exact word matches
    let exactMatches = 0;
    let partialMatches = 0;

    for (const patternWord of patternWords) {
      // Skip very short words for partial matching
      if (patternWord.length < 3) {
        if (inputWords.includes(patternWord)) {
          exactMatches++;
        }
        continue;
      }

      // Check for exact match
      if (inputWords.includes(patternWord)) {
        exactMatches++;
      } else {
        // Check for partial match (one word contains the other)
        const hasPartial = inputWords.some(inputWord =>
          inputWord.length >= 3 && (
            inputWord.includes(patternWord) || patternWord.includes(inputWord)
          )
        );
        if (hasPartial) {
          partialMatches++;
        }
      }
    }

    if (exactMatches === 0 && partialMatches === 0) {
      return 0;
    }

    // Calculate score: exact matches worth more than partial
    const totalWords = patternWords.length;
    const score = (exactMatches + partialMatches * 0.5) / totalWords;

    return Math.min(score, 0.85); // Cap partial matches below exact substring match
  }

  /**
   * Match user input to an intent
   * Returns { intent, confidence, response } or null
   */
  matchIntent(userInput) {
    if (!userInput || typeof userInput !== 'string') {
      return null;
    }

    let bestMatch = null;
    let highestScore = 0;
    const CONFIDENCE_THRESHOLD = 0.6;

    // Try to match against all intents
    for (const intentData of this.intents) {
      for (const pattern of intentData.patterns) {
        const score = this.calculateSimilarity(userInput, pattern);

        if (score > highestScore) {
          highestScore = score;
          bestMatch = {
            intent: intentData.intent,
            confidence: score,
            responses: intentData.responses
          };
        }
      }
    }

    // Only return if confidence meets threshold
    if (bestMatch && highestScore >= CONFIDENCE_THRESHOLD) {
      // Select a random response from available responses
      const responseIndex = Math.floor(Math.random() * bestMatch.responses.length);
      return {
        intent: bestMatch.intent,
        confidence: highestScore,
        response: bestMatch.responses[responseIndex]
      };
    }

    return null;
  }

  /**
   * Rephrase unknown input without inventing information
   * Acknowledges the question and directs to available topics
   */
  generateFallbackResponse(userInput) {
    const availableTopics = this.intents
      .map(intent => intent.intent)
      .filter(intent => !['greeting', 'goodbye'].includes(intent))
      .join(', ');

    // Simple rephrasing templates that don't invent information
    const templates = [
      `I understand you're asking about "${userInput}". I don't have specific information about that topic. I can help with: ${availableTopics}.`,
      `I'm not sure about "${userInput}" specifically. The topics I can assist with are: ${availableTopics}.`,
      `That's an interesting question about "${userInput}". I can provide information on: ${availableTopics}. Would any of these help?`,
      `I don't have information about "${userInput}" in my knowledge base. I'm equipped to answer questions about: ${availableTopics}.`
    ];

    // Select random template
    const templateIndex = Math.floor(Math.random() * templates.length);
    return templates[templateIndex];
  }

  /**
   * Main chat function - processes user input and returns response
   * @param {string} userInput - The user's message
   * @returns {Object} Response object with text, intent, and confidence
   */
  chat(userInput) {
    // Validate input
    if (!userInput || typeof userInput !== 'string' || userInput.trim() === '') {
      return {
        response: "I didn't receive any input. How can I help you?",
        intent: null,
        confidence: 0,
        source: 'validation'
      };
    }

    // Try to match intent
    const matchResult = this.matchIntent(userInput);

    if (matchResult) {
      // Return deterministic answer from FAQ
      return {
        response: matchResult.response,
        intent: matchResult.intent,
        confidence: matchResult.confidence,
        source: 'faq'
      };
    }

    // Fallback: rephrase without inventing information
    return {
      response: this.generateFallbackResponse(userInput),
      intent: 'unknown',
      confidence: 0,
      source: 'fallback'
    };
  }

  /**
   * Get all available intents (for debugging/information)
   */
  getAvailableIntents() {
    return this.intents.map(intent => ({
      intent: intent.intent,
      patterns: intent.patterns
    }));
  }

  /**
   * Get business information
   */
  getBusinessInfo() {
    return this.businessInfo.business || {};
  }
}

// Export for use in other modules
module.exports = Chatbot;

// Example usage if run directly
if (require.main === module) {
  const chatbot = new Chatbot();

  console.log('=== Chatbot Intent Matching Demo ===\n');
  console.log('Business:', chatbot.getBusinessInfo().name);
  console.log('Available intents:', chatbot.getAvailableIntents().map(i => i.intent).join(', '));
  console.log('\n=== Test Queries ===\n');

  // Test queries
  const testQueries = [
    'Hello there!',
    'What features do you have?',
    'How much does it cost?',
    'What is the meaning of life?', // Should trigger fallback
    'Can you help me?',
    'Thanks!'
  ];

  testQueries.forEach(query => {
    const result = chatbot.chat(query);
    console.log(`User: ${query}`);
    console.log(`Bot: ${result.response}`);
    console.log(`[Intent: ${result.intent}, Confidence: ${result.confidence.toFixed(2)}, Source: ${result.source}]`);
    console.log('---\n');
  });
}
