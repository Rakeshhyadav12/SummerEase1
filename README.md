# SummerEase - AI Multilingual Content Summarizer

A production-ready Django web application that processes PDFs and YouTube links, generates intelligent summaries, translates them into multiple languages (Kannada, Hindi, Telugu), provides text-to-speech (TTS) audio files, and optionally fires an n8n webhook email delivery.

## Features

- **Document Processing**: Use `fitz` (PyMuPDF) to handle and chunk large PDF files securely.
- **YouTube Transcript**: Fetch and clean English transcripts instantly from standard YouTube links.
- **AI Summarization**: Integrates with OpenAI APIs to process large text and extract insights and bullet points.
- **Localization**: Uses Deep Translator to translate LLM outputs smoothly without character limits holding us back.
- **Audio Output**: Uses Google TTS (`gTTS`) to immediately construct and save `.mp3` podcasts of your summaries.
- **Webhook Integration**: Send HTTP POST requests to your n8n workflow for email automation.
- **Asynchronous Execution**: Thread-based background workers keep the REST API non-blocking.
- **Stunning Frontend**: Ships with a glassmorphism dynamic UI using Vanilla JS + Tailwind.

## Setup Instructions

### Environment Setup

1. Copy `.env.example` to `.env`.
2. Fill your `.env` with an OpenAI Key and an n8n webhook URL.

```env
OPENAI_API_KEY=sk-xxxx
N8N_WEBHOOK_URL=https://your-n8n.com/webhook/...
```

### Installation

1. Activate your virtual environment: `.\venv\Scripts\activate` (Windows)
2. Install dependencies: `pip install -r requirements.txt`
3. Run migrations: `python manage.py migrate`

### Running the App

1. **Backend**: 
   ```bash
   python manage.py runserver
   ```
2. **Frontend**: 
   Since it's a completely decoupled frontend, you can serve it via Live Server, or simple python server:
   ```bash
   cd frontend
   python -m http.server 3000
   ```
   Navigate to `http://localhost:3000` to interact.

## Architecture & Code

- Backend is entirely modular inside `api/services/`.
- Frontend implements a background polling architecture to fetch threaded results via DRF.
