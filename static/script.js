const chatForm = document.getElementById('chat-form');
const chatInput = document.getElementById('chat-input');
const chatMessages = document.getElementById('chat-messages');

chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();

    const message = chatInput.value;
    if (!message) return;

    appendMessage(message, 'user');
    chatInput.value = '';

    const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ message }),
    });

    const data = await response.json();
    appendMessage(data.message, 'assistant');
});

function appendMessage(message, sender) {
    const messageElement = document.createElement('div');
    messageElement.classList.add('message', `${sender}-message`);
    
    // User messages are always plain text to prevent XSS
    // Assistant messages may contain formatted content, so sanitize them
    if (sender === 'user') {
        messageElement.textContent = message;
    } else {
        // Sanitize assistant messages to allow safe HTML while preventing XSS
        messageElement.innerHTML = DOMPurify.sanitize(message);
    }
    
    chatMessages.appendChild(messageElement);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}
