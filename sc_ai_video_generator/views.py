from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .text_ai import OpenAIHelper  # ✅ Ensure correct import

class GenerateVideoView(APIView):
    @swagger_auto_schema(
        operation_summary="Generate AI Video",
        operation_description="Generate a video based on an AI-generated image and voiceover.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["topic"],
            properties={
                "topic": openapi.Schema(type=openapi.TYPE_STRING, description="Enter the topic for the AI-generated video")
            }
        ),
        responses={
            200: openapi.Response(
                "Video Generation Response",
                openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        "video_path": openapi.Schema(type=openapi.TYPE_STRING, description="Path to the generated video")
                    }
                )
            ),
            400: openapi.Response("Bad Request"),
            500: openapi.Response("Internal Server Error"),
        }
    )
    def post(self, request):
        topic = request.data.get("topic", None)  # 🔄 Changed from GET to POST

        if not topic:
            return Response({"error": "Topic is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # ✅ Call AI Video Generation Process
            ai_helper = OpenAIHelper()
            video_path = ai_helper.generate_video_from_prompt(topic)

            if "❌" in video_path:  # Check for failure messages
                return Response({"error": video_path}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            return Response({"video_path": video_path}, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": f"Failed to process request: {str(e)}"}, 
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)
