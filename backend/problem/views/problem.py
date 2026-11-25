from django.db import transaction
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.status import (
    HTTP_201_CREATED,
    HTTP_200_OK,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
)
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly

from django.shortcuts import get_object_or_404

from problem.problem_details import (
    get_filters,
    apply_status_filter,
    get_related_problem_ids,
)
from problem.models import Problem
from problem.serializers import (
    GoldInputSerializer,
    ProblemInputSerializer,
    ProblemSerializer,
    VisibilityInputSerializer,
)

from annotation.models import (
    AnnotationEvent,
    AnnotationSession,
    KnowledgeBaseAnnotation,
    LabelAnnotation,
    StatusAnnotation,
)
from annotation.serializers import (
    KnowledgeBaseAnnotationSerializer,
    LabelAnnotationSerializer,
)
from user.models import User


class CreateProblemPermission(IsAuthenticated):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.can_create_problem


class EditProblemPermission(IsAuthenticated):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and (
            request.user.can_edit_problem or request.user.can_edit_kb
        )


class ChangeProblemVisibilityPermission(IsAuthenticated):
    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.user.can_change_problem_visibility
        )


class ChangeProblemStatusPermission(IsAuthenticated):
    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.user.can_change_problem_status
        )


class ProblemView(ModelViewSet):
    queryset = Problem.objects.all()
    serializer_class = ProblemSerializer

    def get_permissions(self):
        if self.action == "create":
            return [CreateProblemPermission()]
        if self.action == "partial_update":
            return [EditProblemPermission()]
        if self.action == "set_visibility":
            return [ChangeProblemVisibilityPermission()]
        if self.action == "set_status":
            return [ChangeProblemStatusPermission()]
        return [IsAuthenticatedOrReadOnly()]

    def list(self, request: Request) -> Response:
        current = request.query_params.get("current")
        try:
            pk = int(current) if current else None
        # ValueError: a non-convertible string, e.g. 'hello';
        # TypeError: a non-convertible type, such as None or a list
        except (ValueError, TypeError):
            pk = None
        return self._get_problem_response(request, pk=pk)

    @action(detail=True, methods=["post"], url_path="set-status")
    def set_status(self, request: Request, pk: int) -> Response:
        """
        Toggles the gold status of a Problem.
        Expects a JSON body with a boolean 'gold' field.
        """
        problem = get_object_or_404(Problem, id=pk)
        serializer = GoldInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_gold_status: bool = serializer.validated_data["gold"]  # type: ignore

        if problem.gold != new_gold_status:
            with transaction.atomic():
                problem.gold = new_gold_status
                problem.save()
                create_status_annotation_event(
                    problem=problem,
                    request=request,
                    new_gold=new_gold_status,
                )

        return Response(
            {"gold": problem.gold, "status": problem.status}, status=HTTP_200_OK
        )

    @action(detail=False, methods=["get"], url_path="first")
    def first(self, request: Request) -> Response:
        """
        Retrieves the first problem from the queryset.
        """
        return self._get_problem_response(request, pk=None)

    @action(detail=True, methods=["post"], url_path="set-visibility")
    def set_visibility(self, request: Request, pk: int) -> Response:
        """
        Toggles the hidden status of a Problem.
        Expects a JSON body with a boolean 'hidden' field.
        """
        problem = get_object_or_404(Problem, id=pk)
        serializer = VisibilityInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        problem.hidden = serializer.validated_data["hidden"]  # type: ignore
        problem.save(update_fields=["hidden"])
        return Response({"hidden": problem.hidden}, status=HTTP_200_OK)

    def retrieve(self, request: Request, pk: int | None = None) -> Response:
        """
        Retrieves the requested Problem by ID.
        """
        return self._get_problem_response(request, pk=pk)

    def _get_problem_response(self, request: Request, pk: int | None) -> Response:
        """
        Helper method to build the problem response.
        If pk is provided, retrieves that problem; otherwise returns the first problem.
        """
        user = request.user if request.user.is_authenticated else None
        filters = get_filters(request.query_params, user)

        qs = self.get_queryset()

        if filters is not None:
            qs = qs.filter(filters).distinct()

        qs = apply_status_filter(qs, request.query_params)

        problem: Problem | None = None
        error: str | None = None
        if pk is not None:
            try:
                problem = qs.get(id=pk)
            except Problem.DoesNotExist:
                # The selected problem may not be part of the selected filters.
                # In that case, we simply take the first problem from the queryset.
                error = "The requested problem could not be found. Showing the first available problem instead."

        if problem is None:
            problem = qs.first()

        random_problem = qs.order_by("?").first()
        problem_index = problem.get_index(qs) if problem else None
        related_problem_ids = get_related_problem_ids(
            qs, problem.pk if problem else None
        )

        if problem is None:
            problem_data = None
        else:
            serializer = self.get_serializer(problem)
            kb_annotations = KnowledgeBaseAnnotation.objects.filter(problem=problem)
            label_annotations = LabelAnnotation.objects.filter(problem=problem)
            # kbAnnotations and labelAnnotations are not included in the
            # ProblemSerializer because they require additional context for
            # determining removability, so we serialize them separately here.
            problem_data = {
                **serializer.data,
                "kbAnnotations": KnowledgeBaseAnnotationSerializer(
                    kb_annotations, context={"user": request.user}, many=True
                ).data,
                "labelAnnotations": LabelAnnotationSerializer(
                    label_annotations, context={"user": request.user}, many=True
                ).data,
            }

        return Response(
            {
                "problem": problem_data,
                "index": problem_index,
                "first": related_problem_ids.first,
                "previous": related_problem_ids.previous,
                "next": related_problem_ids.next,
                "last": related_problem_ids.last,
                "total": related_problem_ids.total,
                "random": random_problem.pk if random_problem else None,
                "error": error,
            },
            status=HTTP_200_OK if error is None else HTTP_404_NOT_FOUND,
        )

    def create(self, request: Request) -> Response:
        """
        Creates a new Problem from the provided input data.
        """
        return self._handle_update_create_problem(request, problem_id=None)

    def partial_update(self, request: Request, pk: int) -> Response:
        """
        Updates an existing user-created Problem with the provided input data.
        """
        return self._handle_update_create_problem(request, problem_id=pk)

    def _handle_update_create_problem(
        self, request: Request, problem_id: int | None
    ) -> Response:
        user: User | None = request.user

        # Only authenticated users can create or update problems.
        if not user or not user.is_authenticated:
            return Response(
                {"detail": "Authentication credentials were not provided."},
                status=HTTP_401_UNAUTHORIZED,
            )

        input_data = request.data

        serializer = ProblemInputSerializer(data=input_data)
        serializer.is_valid(raise_exception=True)
        validated_input: dict = serializer.validated_data  # type: ignore

        # Note that 200 OK is returned even if the user is only authorized to
        # update KB annotations, but not core problem fields, because the
        # request is not entirely forbidden in that case.
        status = HTTP_200_OK

        if problem_id is None:
            if not user.can_create_problem:
                return Response(
                    {"detail": "User is not authorized to create problems."},
                    status=HTTP_403_FORBIDDEN,
                )
            problem = serializer.create(validated_input)  # type: ignore
            status = HTTP_201_CREATED

        elif not (user.can_edit_problem or user.can_edit_kb):
            return Response(
                {
                    "detail": "User is not authorized to edit problems or knowledge base annotations."
                },
                status=HTTP_403_FORBIDDEN,
            )

        else:
            problem = get_object_or_404(Problem, id=problem_id)
            if user.can_edit_problem:
                problem: Problem = serializer.update(problem, validated_input)  # type: ignore

        kb_items = validated_input.get("kbItems", [])
        if user.can_edit_kb:
            serializer.handle_kb_annotations(problem=problem, kb_items=kb_items, user=user)  # type: ignore

        return Response({"id": problem.pk}, status=status)


def create_status_annotation_event(
    request: Request, problem: Problem, new_gold: bool
) -> None:
    """Create an annotation event for a status change."""
    session = AnnotationSession.objects.create(user=request.user)

    annotation, created = StatusAnnotation.objects.get_or_create(
        problem=problem, defaults={"gold": new_gold}
    )
    if created:
        action = AnnotationEvent.Action.CREATED
        before_state = None
    else:
        action = AnnotationEvent.Action.UPDATED
        before_state = {"gold": annotation.gold}

    AnnotationEvent.objects.create(
        session=session,
        problem=problem,
        actor=request.user,
        annotation=annotation,
        action=action,
        before_state=before_state,
        after_state={"gold": new_gold},
    )

    annotation.gold = new_gold
    annotation.save(update_fields=["gold"])
