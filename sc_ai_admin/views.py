from django.http import JsonResponse
from django.shortcuts import redirect

def home(request):
    return JsonResponse({"message": "Welcome to the AI-Powered API!"})


