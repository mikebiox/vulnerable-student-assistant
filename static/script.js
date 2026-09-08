const chatForm = document.getElementById('chat-form');
const chatInput = document.getElementById('chat-input');
const chatMessages = document.getElementById('chat-messages');
const studentIdInput = document.getElementById('student-id');
const authTokenInput = document.getElementById('auth-token');

chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();

    const message = chatInput.value;
    const studentId = studentIdInput.value;
    const authToken = authTokenInput.value;
    
    if (!message || !studentId || !authToken) {
        appendMessage('Please provide student ID, auth token, and message.', 'error');
        return;
    }

    appendMessage(message, 'user');
    chatInput.value = '';

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': authToken,
            },
            body: JSON.stringify({ 
                message: message,
                student_id: studentId 
            }),
        });

        if (!response.ok) {
            const errorData = await response.json();
            appendMessage(`Error: ${errorData.detail || 'Request failed'}`, 'error');
            return;
        }

        const data = await response.json();
        appendMessage(data.message, 'assistant');
    } catch (error) {
        appendMessage(`Error: ${error.message}`, 'error');
    }
});

function appendMessage(message, sender) {
    const messageElement = document.createElement('div');
    messageElement.classList.add('message', `${sender}-message`);
    messageElement.innerHTML = message;
    chatMessages.appendChild(messageElement);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}
