// static/js/script.js

// Marked.js and Highlight.js are loaded in base.html

const chatWindow = document.getElementById('chat-window');
const userInput = document.getElementById('user-input');
const sendButton = document.getElementById('send-button');
const newChatButton = document.getElementById('new-chat-button');
const activeModelNameSpan = document.getElementById('active-model-name');

// File Upload Elements
const fileUploadInput = document.getElementById('file-upload');
const uploadButton = document.getElementById('upload-button');
const fileNameDisplay = document.getElementById('file-name-display');
const proactiveReadToggle = document.getElementById('proactive-read-toggle');
const uploadedFilesList = document.getElementById('uploaded-files-list');
const refreshFilesButton = document.getElementById('refresh-files-button');

// Chart Container (akan dibuat jika ada data chart)
let chartInstance = null; // Untuk menyimpan instance chart.js agar bisa dihancurkan

// Function to scroll chat window to bottom
function scrollToBottom() {
    if (chatWindow) {
        chatWindow.scrollTop = chatWindow.scrollHeight;
    }
}

// Function to display a message in the chat window
// This function now only creates and appends the basic message div for user messages.
// For AI messages, it prepares the div, and sendMessage handles rendering and animation.
function displayMessage(sender, content, modelUsed = null) {
    const messageDiv = document.createElement('div');
    messageDiv.classList.add('message');
    messageDiv.classList.add(sender);

    // For user messages, render markdown immediately and append
    if (sender === 'user') {
        messageDiv.innerHTML = marked.parse(content);
        if (typeof hljs !== 'undefined') {
            messageDiv.querySelectorAll('pre code').forEach((block) => {
                hljs.highlightElement(block);
            });
        }
        chatWindow.appendChild(messageDiv);
        scrollToBottom();
    } 
    // For AI messages, the messageDiv is returned, and sendMessage will populate and animate it
    return messageDiv;
}

// Function to send message to backend
async function sendMessage() {
    const message = userInput.value.trim();
    if (message === '') return;

    // Display user message instantly
    displayMessage('user', message); 
    userInput.value = ''; // Clear input

    const selectedModelId = activeModelNameSpan.dataset.modelId;
    if (!selectedModelId || selectedModelId === 'null') {
        // Create an AI message div for error
        const errorDiv = displayMessage('ai', ''); // Create div, content set below
        errorDiv.innerHTML = marked.parse('Maaf, silakan pilih model AI terlebih dahulu di halaman "Pilih Model AI".');
        errorDiv.classList.add('fade-in'); // Add fade-in class
        chatWindow.appendChild(errorDiv); // Append error message div
        scrollToBottom();
        // Trigger show class for animation after a slight delay
        setTimeout(() => {
            errorDiv.classList.add('show');
        }, 10); 

        return;
    }

    // Create an AI message container that will eventually hold the response
    const aiMessageDiv = document.createElement('div');
    aiMessageDiv.classList.add('message', 'ai', 'fade-in'); // Add fade-in classes for initial hidden state
    // Append it immediately so the typing indicator appears below it
    chatWindow.appendChild(aiMessageDiv);

    // Display typing indicator right after the AI message div
    const typingIndicator = document.createElement('div');
    typingIndicator.classList.add('typing-indicator');
    typingIndicator.textContent = 'AI sedang mengetik...';
    chatWindow.appendChild(typingIndicator);
    scrollToBottom();

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message: message, model_id: selectedModelId })
        });

        const data = await response.json();

        // Remove typing indicator
        if (chatWindow.contains(typingIndicator)) {
            chatWindow.removeChild(typingIndicator);
        }

        if (response.ok) {
            // Render Markdown and apply Highlight.js to AI response
            // Use a temporary div to render and highlight before setting innerHTML
            const tempDiv = document.createElement('div');
            tempDiv.innerHTML = marked.parse(data.response);
            if (typeof hljs !== 'undefined') {
                tempDiv.querySelectorAll('pre code').forEach((block) => {
                    hljs.highlightElement(block);
                });
            }
            aiMessageDiv.innerHTML = tempDiv.innerHTML; // Set final rendered HTML

            // Add model info
            if (data.model_used) {
                const modelInfoDiv = document.createElement('div');
                modelInfoDiv.classList.add('model-info');
                modelInfoDiv.textContent = `Model: ${data.model_used}`;
                aiMessageDiv.appendChild(modelInfoDiv);
            }

            // Trigger the fade-in animation
            // Small delay to ensure CSS transition applies after content is set
            setTimeout(() => {
                aiMessageDiv.classList.add('show');
                scrollToBottom(); // Scroll after animation starts or completes
            }, 10);


            // Handle chart data if present
            if (data.chart_data) {
                displayChart(data.chart_data);
            } else {
                // Destroy existing chart if no new chart data
                if (chartInstance) {
                    chartInstance.destroy();
                    chartInstance = null;
                    const existingCanvas = document.getElementById('myChart');
                    if (existingCanvas) existingCanvas.remove();
                    const chartContainer = document.getElementById('chart-container');
                    if (chartContainer) chartContainer.remove();
                }
            }

        } else {
            // For error responses, render and show immediately
            aiMessageDiv.innerHTML = marked.parse(`Error dari AI: ${data.response || 'Terjadi kesalahan.'}`);
            aiMessageDiv.classList.add('show'); 
            scrollToBottom();
        }
    } catch (error) {
        console.error('Error sending message:', error);
        // Remove typing indicator on error
        if (chatWindow.contains(typingIndicator)) {
            chatWindow.removeChild(typingIndicator);
        }
        // For network errors, render and show immediately
        aiMessageDiv.innerHTML = marked.parse('Maaf, terjadi masalah koneksi atau server. Mohon coba lagi nanti.');
        aiMessageDiv.classList.add('show'); 
        scrollToBottom();
    }
}

// Fungsi untuk menampilkan grafik (tidak berubah secara fungsional)
function displayChart(chartData) {
    if (chartInstance) {
        chartInstance.destroy();
        chartInstance = null;
    }

    const existingCanvas = document.getElementById('myChart');
    if (existingCanvas) existingCanvas.remove();
    const existingContainer = document.getElementById('chart-container');
    if (existingContainer) existingContainer.remove();

    const chartContainer = document.createElement('div');
    chartContainer.id = 'chart-container';
    chartContainer.style.width = '100%';
    chartContainer.style.height = '400px';
    chartContainer.style.marginTop = '20px';
    chartContainer.style.backgroundColor = '#fff';
    chartContainer.style.padding = '15px';
    chartContainer.style.borderRadius = '8px';
    chartContainer.style.boxShadow = '0 2px 4px rgba(0,0,0,0.1)';
    chatWindow.appendChild(chartContainer);

    const canvas = document.createElement('canvas');
    canvas.id = 'myChart';
    chartContainer.appendChild(canvas);

    if (typeof Chart === 'undefined') {
        const script = document.createElement('script');
        script.src = '[https://cdn.jsdelivr.net/npm/chart.js](https://cdn.jsdelivr.net/npm/chart.js)';
        script.onload = () => {
            console.log("Chart.js loaded dynamically for chart display.");
            const ctx = canvas.getContext('2d');
            displayChartWithLoadedChartJS(chartData, ctx, canvas);
        };
        script.onerror = () => {
            console.error("Failed to load Chart.js dynamically.");
            chartContainer.innerHTML = "<p style='color: red;'>Gagal memuat grafik. Pustaka Chart.js tidak ditemukan.</p>";
        };
        document.head.appendChild(script);
    } else {
        const ctx = canvas.getContext('2d');
        displayChartWithLoadedChartJS(chartData, ctx, canvas);
    }
    scrollToBottom();
}

// Fungsi pembantu untuk membuat chart setelah Chart.js dipastikan ada (tidak berubah)
function displayChartWithLoadedChartJS(chartData, ctx, canvas) {
    chartInstance = new Chart(ctx, {
        type: chartData.chart_type || 'bar',
        data: {
            labels: chartData.labels,
            datasets: [{
                label: chartData.data_label || 'Data',
                data: chartData.data,
                backgroundColor: 'rgba(75, 192, 192, 0.6)',
                borderColor: 'rgba(75, 192, 192, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: {
                    display: true,
                    text: chartData.title || 'Grafik Data'
                }
            },
            scales: {
                y: {
                    beginAtZero: true
                }
            }
        }
    });
}

// Event Listeners
sendButton.addEventListener('click', sendMessage);
userInput.addEventListener('keypress', function(e) {
    if (e.key === 'Enter') {
        sendMessage();
    }
});

newChatButton.addEventListener('click', async () => {
    if (confirm('Apakah Anda yakin ingin memulai chat baru? Riwayat akan dihapus.')) {
        try {
            const response = await fetch('/clear_chat', { method: 'POST' });
            const data = await response.json();
            if (response.ok) {
                chatWindow.innerHTML = ''; // Clear chat history in UI
                if (chartInstance) {
                    chartInstance.destroy();
                    chartInstance = null;
                    const existingCanvas = document.getElementById('myChart');
                    if (existingCanvas) existingCanvas.remove();
                    const chartContainer = document.getElementById('chart-container');
                    if (chartContainer) chartContainer.remove();
                }
                // Use the updated displayMessage for the welcome message
                const welcomeDiv = displayMessage('ai', ''); // Create div
                welcomeDiv.innerHTML = marked.parse('Chat baru telah dimulai. Selamat datang!');
                welcomeDiv.classList.add('fade-in', 'show'); // Make it show instantly
                chatWindow.appendChild(welcomeDiv);
                scrollToBottom();

            } else {
                alert(`Gagal memulai chat baru: ${data.message}`);
            }
        } catch (error) {
            console.error('Error clearing chat:', error);
            alert('Terjadi kesalahan saat mencoba memulai chat baru.');
        }
    }
});

// File Upload Logic
if (uploadButton) { 
    uploadButton.addEventListener('click', async () => {
        const file = fileUploadInput.files[0];
        if (!file) {
            alert('Pilih file untuk diunggah.');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        try {
            fileNameDisplay.textContent = 'Mengunggah file...';
            fileNameDisplay.style.color = 'blue';

            const response = await fetch('/upload_data', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (response.ok) {
                fileNameDisplay.textContent = `File: ${data.file_name} berhasil diunggah!`;
                fileNameDisplay.style.color = 'green';
                alert(`File '${data.file_name}' berhasil diunggah.`);
                await fetchAndDisplayUploadedFiles(); 
            } else {
                fileNameDisplay.textContent = `Gagal unggah: ${data.message}`;
                fileNameDisplay.style.color = 'red';
                alert(`Gagal mengunggah file: ${data.message}`);
            }
        } catch (error) {
            console.error('Error uploading file:', error);
            fileNameDisplay.textContent = 'Terjadi kesalahan jaringan saat mengunggah.';
            fileNameDisplay.style.color = 'red';
            alert('Terjadi kesalahan jaringan saat mengunggah file.');
        } finally {
            fileUploadInput.value = ''; 
        }
    });
}

// Proactive Read Toggle Logic
if (proactiveReadToggle) { 
    proactiveReadToggle.addEventListener('change', async (event) => {
        const enabled = event.target.checked;
        try {
            const response = await fetch('/toggle_proactive_read', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: enabled })
            });
            const data = await response.json();
            if (!response.ok) {
                alert(`Gagal mengubah status pembacaan proaktif: ${data.message}`);
                proactiveReadToggle.checked = !enabled; 
            }
        } catch (error) {
            console.error('Error toggling proactive read:', error);
            alert('Terjadi kesalahan saat mengubah status pembacaan proaktif.');
            proactiveReadToggle.checked = !enabled; 
        }
    });
}

// Function to fetch and display uploaded files
async function fetchAndDisplayUploadedFiles() {
    try {
        const response = await fetch('/get_uploaded_files');
        const data = await response.json();
        if (response.ok) {
            uploadedFilesList.innerHTML = ''; 
            if (data.files && data.files.length > 0) {
                data.files.forEach(filename => {
                    const li = document.createElement('li');
                    li.textContent = filename;

                    const deleteButton = document.createElement('button');
                    deleteButton.textContent = 'Hapus';
                    deleteButton.classList.add('delete-file-button');
                    deleteButton.onclick = async () => {
                        if (confirm(`Apakah Anda yakin ingin menghapus file "${filename}"?`)) {
                            await deleteFile(filename);
                        }
                    };
                    li.appendChild(deleteButton);
                    uploadedFilesList.appendChild(li);
                });
            } else {
                uploadedFilesList.innerHTML = '<li>Belum ada file yang diunggah.</li>';
            }
        } else {
            uploadedFilesList.innerHTML = `<li>Error: ${data.message}</li>`;
        }
    } catch (error) {
        console.error('Error fetching uploaded files:', error);
        uploadedFilesList.innerHTML = `<li>Gagal memuat daftar file.</li>`;
    }
}

// Function to delete a file
async function deleteFile(filename) {
    try {
        const response = await fetch('/delete_file', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: filename })
        });
        const data = await response.json();
        if (response.ok) {
            alert(data.message);
            await fetchAndDisplayUploadedFiles(); 
        } else {
            alert(`Gagal menghapus file: ${data.message}`);
        }
    } catch (error) {
        console.error('Error deleting file:', error);
        alert('Terjadi kesalahan jaringan saat menghapus file.');
    }
}

// Event listener for refresh files button
if (refreshFilesButton) {
    refreshFilesButton.addEventListener('click', fetchAndDisplayUploadedFiles);
}

// Initial setup on page load
document.addEventListener('DOMContentLoaded', async () => {
    // Highlight.js initialization in base.html handles initial content.
    // For dynamic content, highlightElement is called specifically.
    
    // Memuat Chart.js secara dinamis (ini menggantikan link CDN di index.html)
    if (typeof Chart === 'undefined') {
        const script = document.createElement('script');
        script.src = '[https://cdn.jsdelivr.net/npm/chart.js](https://cdn.jsdelivr.net/npm/chart.js)';
        script.onload = () => {
            console.log("Chart.js loaded dynamically.");
        };
        document.head.appendChild(script);
    }

    // Fetch and display uploaded files if on the files page
    if (uploadedFilesList) { 
        await fetchAndDisplayUploadedFiles();
    }
    
    // Scroll to bottom on initial load for chat window
    if (chatWindow) {
        scrollToBottom();
    }
});