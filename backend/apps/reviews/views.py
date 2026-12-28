"""Reviews (C3).

    GET    products/:slug/reviews/   anyone: summary, visible reviews (newest first), and `me` for the viewer
    POST   products/:slug/reviews/   customer who received the product: {rating 1..5, text}
    PATCH  reviews/:id/              author: change rating or text
    DELETE reviews/:id/              author
    PATCH  admin/reviews/:id/        admin: {is_hidden}
"""
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.common.permissions import IsAdmin, IsCustomer

from . import services
from .models import Review
from .serializers import ReviewEditSerializer, ReviewSerializer, ReviewWriteSerializer


def visible_product(slug):
    from apps.vendors.plans import selling_filter
    return get_object_or_404(Product.objects.filter(selling_filter()), slug=slug, status=Product.Status.ACTIVE, vendor__status="active")


def reviews_qs():
    return Review.objects.filter(is_hidden=False).select_related("user", "order_item__order__checkout")


def error(exc):
    return Response({exc.field: [str(exc)]}, status=exc.code)


class ProductReviewsView(generics.ListAPIView):
    serializer_class = ReviewSerializer

    def get_permissions(self):
        return [IsCustomer()] if self.request.method == "POST" else [AllowAny()]

    def get_queryset(self):
        return reviews_qs().filter(product=self.product)

    def list(self, request, slug):
        self.product = visible_product(slug)
        response = super().list(request)
        mine = Review.objects.filter(product=self.product, user=request.user).first() if request.user.is_authenticated else None
        response.data["summary"] = {"average": str(self.product.rating_avg), "count": self.product.rating_count,
                                    "stars": services.distribution(self.product)}
        response.data["me"] = {"state": services.review_state(request.user, self.product),
                               "review": ReviewSerializer(mine, context={"request": request}).data if mine else None}
        return response

    def post(self, request, slug):
        product = visible_product(slug)
        data = ReviewWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            review = services.create_review(request.user, product, **data.validated_data)
        except services.ReviewError as exc:
            return error(exc)
        return Response(ReviewSerializer(review, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MyReviewView(APIView):
    permission_classes = [IsCustomer]

    def patch(self, request, pk):
        review = get_object_or_404(Review, pk=pk, user=request.user)
        data = ReviewEditSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        review = services.update_review(review, **data.validated_data)
        return Response(ReviewSerializer(review, context={"request": request}).data)

    def delete(self, request, pk):
        services.delete_review(get_object_or_404(Review, pk=pk, user=request.user))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminReviewView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        review = get_object_or_404(Review, pk=pk)
        services.set_hidden(review, bool(request.data.get("is_hidden")))
        return Response({"id": review.pk, "is_hidden": review.is_hidden})
