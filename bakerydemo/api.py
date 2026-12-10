from wagtail.api.v2.views import PagesAPIViewSet
from wagtail.api.v2.router import WagtailAPIRouter
from wagtail.images.api.v2.views import ImagesAPIViewSet
from wagtail.documents.api.v2.views import DocumentsAPIViewSet


class _NoTrailingQuestionMark:
    """`find/` 의 리다이렉트 주소 끝에 붙는 빈 `?` 를 떼어 이전 응답(Wagtail 2.16)과 같게 둔다.

    Wagtail 8은 남은 쿼리 파라미터가 없어도 `<url>?` 로 리다이렉트한다. 외부 연동이
    Location 값을 그대로 쓸 수 있으므로 이전 형태를 유지한다.
    """

    def find_view(self, request):
        response = super().find_view(request)
        location = response['Location']
        if location.endswith('?'):
            response['Location'] = location[:-1]
        return response


class BakeryPagesAPIViewSet(_NoTrailingQuestionMark, PagesAPIViewSet):
    pass


class BakeryImagesAPIViewSet(_NoTrailingQuestionMark, ImagesAPIViewSet):
    pass


class BakeryDocumentsAPIViewSet(_NoTrailingQuestionMark, DocumentsAPIViewSet):
    pass


# Create the router. "wagtailapi" is the URL namespace
api_router = WagtailAPIRouter('wagtailapi')

# Add the three endpoints using the "register_endpoint" method.
# The first parameter is the name of the endpoint (eg. pages, images). This
# is used in the URL of the endpoint
# The second parameter is the endpoint class that handles the requests
api_router.register_endpoint('pages', BakeryPagesAPIViewSet)
api_router.register_endpoint('images', BakeryImagesAPIViewSet)
api_router.register_endpoint('documents', BakeryDocumentsAPIViewSet)
