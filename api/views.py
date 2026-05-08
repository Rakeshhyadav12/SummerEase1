import threading
import logging
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, JSONParser
from rest_framework.response import Response
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import os

from .models import ProcessTask
from .services import (
    extract_text_from_pdf, extract_transcript_from_youtube,
    summarize_text, translate_text, generate_audio, send_n8n_webhook
)

logger = logging.getLogger(__name__)

def run_processing_pipeline(task_id, text, target_language, email, base_url=""):
    task = ProcessTask.objects.get(id=task_id)
    try:
        if not text or len(text.strip()) == 0:
            raise ValueError("No text extracted to process")
            
        task.status = 'SUMMARIZING'
        task.save()
        logger.info(f"Task {task_id}: Summarizing text...")
        summary = summarize_text(text)
        
        task.status = 'TRANSLATING'
        task.save()
        logger.info(f"Task {task_id}: Translating to {target_language}...")
        if target_language != 'en':
            translated_summary = translate_text(summary, target_language)
        else:
            translated_summary = summary
            
        task.status = 'GENERATING_AUDIO'
        task.save()
        logger.info(f"Task {task_id}: Generating audio...")
        audio_url = generate_audio(translated_summary, target_language if target_language != 'en' else 'en')
        
        if email:
            task.status = 'SENDING_EMAIL'
            task.save()
            logger.info(f"Task {task_id}: Sending email...")
            try:
                send_n8n_webhook(translated_summary, audio_url, email, base_url)
            except Exception as e:
                logger.warning(f"Task {task_id}: Email send failed: {str(e)}")
        
        task.status = 'COMPLETED'
        task.result_text = translated_summary
        task.audio_url = audio_url
        task.save()
        logger.info(f"Task {task_id}: Completed successfully")
    except Exception as e:
        logger.error(f"Task {task_id}: Pipeline failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()


@api_view(['POST'])
@parser_classes([MultiPartParser])
def upload_pdf(request):
    pdf_file = request.FILES.get('file')
    target_language = request.data.get('language', 'en')
    email = request.data.get('email', '')
    
    if not pdf_file:
        logger.warning("PDF upload attempted without file")
        return Response({'error': 'No file provided'}, status=400)
    
    # Validate language
    valid_langs = ['en', 'kn', 'hi', 'te']
    if target_language not in valid_langs:
        logger.warning(f"Invalid language requested: {target_language}")
        return Response({'error': f'Invalid language. Supported: {valid_langs}'}, status=400)
    
    # Create task first
    task = ProcessTask.objects.create(status='EXTRACTING', error_message='')
    logger.info(f"Created task {task.id} for PDF upload: {pdf_file.name}")
    
    # Save the file temporarily
    path = default_storage.save(f'tmp/{pdf_file.name}', ContentFile(pdf_file.read()))
    full_path = os.path.join(default_storage.location, path)
    
    try:
        # Extract text synchronously
        logger.info(f"Task {task.id}: Extracting text from PDF...")
        text = extract_text_from_pdf(full_path)
        
        if not text or len(text.strip()) == 0:
            raise ValueError("PDF appears to be empty or could not be read")
            
        logger.info(f"Task {task.id}: Extracted {len(text)} characters")
        
    except Exception as e:
        logger.error(f"Task {task.id}: PDF extraction failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e), 'task_id': task.id}, status=500)
    finally:
        # Clean up tmp file
        try:
            if os.path.exists(full_path):
                os.remove(full_path)
        except Exception as e:
            logger.warning(f"Could not clean up temp file: {str(e)}")
            
    # Start processing thread
    base_url = request.build_absolute_uri('/')
    thread = threading.Thread(target=run_processing_pipeline, args=(task.id, text, target_language, email, base_url))
    thread.daemon = False
    thread.start()
    
    return Response({'task_id': task.id, 'status': 'PROCESSING'})


@api_view(['POST'])
@parser_classes([JSONParser])
def process_youtube(request):
    url = request.data.get('url')
    target_language = request.data.get('language', 'en')
    email = request.data.get('email', '')
    
    if not url or not isinstance(url, str) or len(url.strip()) == 0:
        logger.warning("YouTube processing attempted without valid URL")
        return Response({'error': 'No valid YouTube URL provided'}, status=400)
    
    # Validate language
    valid_langs = ['en', 'kn', 'hi', 'te']
    if target_language not in valid_langs:
        logger.warning(f"Invalid language requested: {target_language}")
        return Response({'error': f'Invalid language. Supported: {valid_langs}'}, status=400)
        
    task = ProcessTask.objects.create(status='EXTRACTING', error_message='')
    logger.info(f"Created task {task.id} for YouTube URL: {url[:50]}...")
    
    try:
        logger.info(f"Task {task.id}: Extracting YouTube transcript...")
        text = extract_transcript_from_youtube(url)
        
        if not text or len(text.strip()) == 0:
            raise ValueError("Could not extract transcript from YouTube video")
            
        logger.info(f"Task {task.id}: Extracted {len(text)} characters")
        
    except Exception as e:
        logger.error(f"Task {task.id}: YouTube extraction failed - {str(e)}")
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e), 'task_id': task.id}, status=500)
    
    # Start processing thread
    base_url = request.build_absolute_uri('/')
    thread = threading.Thread(target=run_processing_pipeline, args=(task.id, text, target_language, email, base_url))
    thread.daemon = False
    thread.start()
    
    return Response({'task_id': task.id, 'status': 'PROCESSING'})

@api_view(['GET'])
def get_task_status(request, task_id):
    try:
        task = ProcessTask.objects.get(id=task_id)
        response_data = {
            'id': task.id,
            'status': task.status,
            'result_text': task.result_text or '',
            'audio_url': task.audio_url or '',
            'error_message': task.error_message or ''
        }
        return Response(response_data)
    except ProcessTask.DoesNotExist:
        logger.warning(f"Status check for non-existent task: {task_id}")
        return Response({'error': 'Task not found'}, status=404)
    except Exception as e:
        logger.error(f"Error retrieving task status: {str(e)}")
        return Response({'error': 'Internal server error'}, status=500)
