const API_BASE = 'http://127.0.0.1:8000/api';

// Elements
const tabPdf = document.getElementById('tabPdf');
const tabYoutube = document.getElementById('tabYoutube');
const pdfZone = document.getElementById('pdfZone');
const youtubeZone = document.getElementById('youtubeZone');
const mainForm = document.getElementById('mainForm');
const pdfFile = document.getElementById('pdfFile');
const fileNameDisplay = document.getElementById('fileNameDisplay');
const loadingOverlay = document.getElementById('loadingOverlay');
const resultsSection = document.getElementById('resultsSection');
const statusText = document.getElementById('statusText');
const resultText = document.getElementById('resultText');
const audioContainer = document.getElementById('audioContainer');
const audioPlayer = document.getElementById('audioPlayer');

let currentMode = 'pdf'; // 'pdf' or 'youtube'
let pollingInterval;

// Tab Switching
function switchTab(mode) {
    currentMode = mode;
    if (mode === 'pdf') {
        tabPdf.classList.add('active', 'text-white');
        tabPdf.classList.remove('text-gray-400');
        tabPdf.querySelector('.tab-bg').classList.remove('opacity-0', 'scale-95');
        
        tabYoutube.classList.remove('active', 'text-white');
        tabYoutube.classList.add('text-gray-400');
        tabYoutube.querySelector('.tab-bg').classList.add('opacity-0', 'scale-95');
        
        pdfZone.classList.remove('hidden');
        youtubeZone.classList.add('hidden');
    } else {
        tabYoutube.classList.add('active', 'text-white');
        tabYoutube.classList.remove('text-gray-400');
        tabYoutube.querySelector('.tab-bg').classList.remove('opacity-0', 'scale-95');
        
        tabPdf.classList.remove('active', 'text-white');
        tabPdf.classList.add('text-gray-400');
        tabPdf.querySelector('.tab-bg').classList.add('opacity-0', 'scale-95');
        
        youtubeZone.classList.remove('hidden');
        pdfZone.classList.add('hidden');
    }
}

tabPdf.addEventListener('click', (e) => { e.preventDefault(); switchTab('pdf'); });
tabYoutube.addEventListener('click', (e) => { e.preventDefault(); switchTab('youtube'); });

// File Input Display
pdfFile.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        fileNameDisplay.textContent = e.target.files[0].name;
        fileNameDisplay.classList.add('text-brand-400');
    } else {
        fileNameDisplay.textContent = 'Supported format: .pdf';
        fileNameDisplay.classList.remove('text-brand-400');
    }
});

// Form Submission
mainForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const language = document.getElementById('languageSelect').value;
    const email = document.getElementById('emailInput').value;
    
    loadingOverlay.classList.remove('hidden');
    loadingOverlay.classList.add('flex');
    resultsSection.classList.add('hidden');
    statusText.textContent = "Initializing pipeline...";

    try {
        let endpoint = '';
        let payload = null;
        let isFormData = false;

        if (currentMode === 'pdf') {
            const file = pdfFile.files[0];
            if (!file) {
                alert("Please select a PDF file.");
                loadingOverlay.classList.add('hidden');
                loadingOverlay.classList.remove('flex');
                return;
            }
            endpoint = `${API_BASE}/upload-pdf/`;
            payload = new FormData();
            payload.append('file', file);
            payload.append('language', language);
            payload.append('email', email);
            isFormData = true;
        } else {
            const urlInput = document.getElementById('youtubeUrl').value;
            if (!urlInput) {
                alert("Please enter a YouTube URL.");
                loadingOverlay.classList.add('hidden');
                loadingOverlay.classList.remove('flex');
                return;
            }
            endpoint = `${API_BASE}/process-youtube/`;
            payload = JSON.stringify({
                url: urlInput,
                language: language,
                email: email
            });
        }

        const headers = isFormData ? {} : { 'Content-Type': 'application/json' };
        
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: headers,
            body: payload
        });

        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.error || 'Failed to start processing');
        }

        // Start polling logic
        pollStatus(data.task_id);

    } catch (error) {
        alert(`Error: ${error.message}`);
        loadingOverlay.classList.add('hidden');
        loadingOverlay.classList.remove('flex');
    }
});

function pollStatus(taskId) {
    statusText.textContent = "Processing... this might take a moment.";
    
    pollingInterval = setInterval(async () => {
        try {
            const response = await fetch(`${API_BASE}/status/${taskId}/`);
            const data = await response.json();
            
            if (data.status) {
                statusText.textContent = `Status: ${data.status.replace(/_/g, ' ')}`;
            }

            if (data.status === 'COMPLETED') {
                clearInterval(pollingInterval);
                showResults(data);
            } else if (data.status === 'FAILED') {
                clearInterval(pollingInterval);
                alert(`Task failed: ${data.error_message}`);
                loadingOverlay.classList.add('hidden');
                loadingOverlay.classList.remove('flex');
            }
        } catch (error) {
            console.error("Polling error", error);
        }
    }, 2000);
}

function showResults(data) {
    loadingOverlay.classList.add('hidden');
    loadingOverlay.classList.remove('flex');
    resultsSection.classList.remove('hidden');

    // Format text rudimentarily from markdown-ish format
    let htmlContent = data.result_text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n\n/g, '<br><br>')
        .replace(/\n- /g, '<br>• ');
        
    resultText.innerHTML = htmlContent;

    if (data.audio_url) {
        audioContainer.classList.remove('hidden');
        audioPlayer.src = `http://127.0.0.1:8000${data.audio_url}`;
    } else {
        audioContainer.classList.add('hidden');
    }
    
    // Smooth scroll to results
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

window.copyResult = () => {
    navigator.clipboard.writeText(resultText.innerText).then(() => {
        alert("Copied to clipboard!");
    });
};
