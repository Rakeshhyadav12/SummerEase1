import threading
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

def run_processing_pipeline(task_id, text, target_language, email):
    task = ProcessTask.objects.get(id=task_id)
    try:
        task.status = 'SUMMARIZING'
        task.save()
        summary = summarize_text(text)
        
        task.status = 'TRANSLATING'
        task.save()
        if target_language != 'en':
            translated_summary = translate_text(summary, target_language)
        else:
            translated_summary = summary
            
        task.status = 'GENERATING_AUDIO'
        task.save()
        audio_url = generate_audio(translated_summary, target_language if target_language != 'en' else 'en')
        
        task.status = 'SENDING_EMAIL'
        task.save()
        send_n8n_webhook(translated_summary, audio_url, email)
        
        task.status = 'COMPLETED'
        task.result_text = translated_summary
        task.audio_url = audio_url
        task.save()
    except Exception as e:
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
        return Response({'error': 'No file provided'}, status=400)
    
    # Save the file temporarily
    path = default_storage.save(f'tmp/{pdf_file.name}', ContentFile(pdf_file.read()))
    full_path = os.path.join(default_storage.location, path)
    
    task = ProcessTask.objects.create()
    
    try:
        # Extract text synchronously because passing file pointer to thread is tricky
        text = extract_text_from_pdf(full_path)
    except Exception as e:
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e)}, status=500)
    finally:
        # Clean up tmp file
        if os.path.exists(full_path):
            os.remove(full_path)
            
    # Start thread
    thread = threading.Thread(target=run_processing_pipeline, args=(task.id, text, target_language, email))
    thread.start()
    
    return Response({'task_id': task.id, 'status': task.status})


@api_view(['POST'])
@parser_classes([JSONParser])
def process_youtube(request):
    url = request.data.get('url')
    target_language = request.data.get('language', 'en')
    email = request.data.get('email', '')
    
    if not url:
        return Response({'error': 'No URL provided'}, status=400)
        
    task = ProcessTask.objects.create()
    
    try:
        text = extract_transcript_from_youtube(url)
    except Exception as e:
        task.status = 'FAILED'
        task.error_message = str(e)
        task.save()
        return Response({'error': str(e)}, status=500)
        
    thread = threading.Thread(target=run_processing_pipeline, args=(task.id, text, target_language, email))
    thread.start()
    
    return Response({'task_id': task.id, 'status': task.status})

@api_view(['GET'])
def get_task_status(request, task_id):
    try:
        task = ProcessTask.objects.get(id=task_id)
        return Response({
            'id': task.id,
            'status': task.status,
            'result_text': task.result_text,
            'audio_url': task.audio_url,
            'error_message': task.error_message
        })
    except ProcessTask.DoesNotExist:
        return Response({'error': 'Task not found'}, status=404)
