"""Synthetic exam cohorts on the disposable PostgreSQL cluster only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from io import BytesIO
from time import perf_counter
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.stre.models import (StreExam, StreQuestion, StreQuestionOption,
                              StreRegistration, StreExamSession, StreResult,
                              StreProctorSnapshot)


def exercise():
    today = timezone.localdate()
    image = BytesIO()
    Image.new('RGB', (320, 240), 'blue').save(image, 'JPEG')
    for size in (100, 250, 500, 1000):
        cache.clear()
        exam = StreExam.objects.create(code=f'QA{size}', exam_date=today,
            last_date=today, fee=0, online_exam_open=True, online_window_start=time(0),
            online_window_end=time.max, online_duration_minutes=90)
        question = StreQuestion.objects.create(exam=exam, class_band='6-8', section='Section A — Mathematics', text='2+2?', marks=2, order=1)
        option = StreQuestionOption.objects.create(question=question, text='4', is_correct=True, order=1)
        StreQuestionOption.objects.create(question=question, text='5', order=2)
        candidates = StreRegistration.objects.bulk_create([
            StreRegistration(exam=exam, registration_no=f'QA{size}-{i:06d}',
                email=f'qa{i}@example.invalid', mobile=str(9000000000+i),
                first_name='Synthetic', last_name='Candidate', father_name='Test',
                exam_mode='online', status=StreRegistration.Status.PAID, subject='Math', class_level='8')
            for i in range(size)])
        def candidate(reg):
            client = APIClient(raise_request_exception=False)
            data = {'token': reg.access_token}
            try:
                for route, payload in [('system-check', data), ('start', data),
                    ('answer', {**data, 'question_id': str(question.id), 'selected_option_id': str(option.id)}),
                    ('snapshot', {**data, 'image': SimpleUploadedFile('test.jpg', image.getvalue(), 'image/jpeg')}),
                    ('state', data), ('submit', data)]:
                    if route == 'submit':
                        # Advance only this synthetic session to its deadline.
                        StreExamSession.objects.filter(registration=reg).update(
                            ends_at=timezone.now() - timedelta(seconds=1))
                    response = client.post(f'/api/v1/stre/exam/{route}/', payload,
                        format='multipart' if route == 'snapshot' else 'json', REMOTE_ADDR='192.0.2.1')
                    if response.status_code != 200:
                        return route, response.status_code
                return 'ok', 200
            finally:
                connections.close_all()
        started = perf_counter()
        with patch('apps.stre.emails.send_feedback_request'), ThreadPoolExecutor(max_workers=16) as pool:
            from collections import Counter
            results = Counter(pool.map(candidate, candidates))
        scored = StreResult.objects.filter(exam=exam, marks=2).count()
        snapshots = StreProctorSnapshot.objects.filter(session__registration__exam=exam).count()
        submitted = StreExamSession.objects.filter(registration__exam=exam, status='submitted').count()
        print(size, results, 'scored', scored, 'snapshots', snapshots, 'submitted', submitted,
              'seconds', round(perf_counter()-started, 2), flush=True)
        if results != {('ok', 200): size} or not scored == snapshots == submitted == size:
            raise RuntimeError('Exam cohort failed')
