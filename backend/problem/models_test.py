import pytest

from annotation.models import KnowledgeBaseAnnotation, LabelAnnotation
from problem.models import Problem


def test_unknown_entailment_label_displays_as_undefined():
    problem = Problem(entailment_label="unknown")
    assert problem.get_entailment_label_display() == "Undefined"


@pytest.mark.django_db
def test_status_bronze_no_annotations(db, non_user_problem):
    """
    A problem with no annotations and gold=False is bronze.

    This also functions as an initial assumption check for the tests below.
    """
    assert non_user_problem.status == Problem.Status.BRONZE


@pytest.mark.django_db
def test_status_gold_without_annotation(db, non_user_problem):
    """A problem with gold=True is gold without annotations."""
    non_user_problem.gold = True
    non_user_problem.save()
    assert non_user_problem.status == Problem.Status.GOLD


@pytest.mark.django_db
def test_status_gold_with_annotation(db, non_user_problem, kb_annotation_by_annotator):
    """A problem with gold=True is gold even with annotations."""
    kb_annotation_by_annotator.problem = non_user_problem
    kb_annotation_by_annotator.save()
    non_user_problem.gold = True
    non_user_problem.save()
    assert non_user_problem.status == Problem.Status.GOLD


@pytest.mark.django_db
def test_status_silver_with_kb_annotation(
    db, non_user_problem, kb_annotation_by_annotator
):
    """A problem with an active KB annotation and gold=False is silver."""
    kb_annotation_by_annotator.problem = non_user_problem
    kb_annotation_by_annotator.save()
    assert non_user_problem.status == Problem.Status.SILVER


@pytest.mark.django_db
def test_status_silver_with_label_annotation(
    db, non_user_problem, annotator_session, sample_label
):
    """A problem with an active label annotation and gold=False is silver."""
    LabelAnnotation.objects.create(
        problem=non_user_problem,
        label=sample_label,
    )
    assert non_user_problem.status == Problem.Status.SILVER


@pytest.mark.django_db
def test_status_bronze_when_all_annotations_removed(
    db, non_user_problem, annotator_session
):
    """A problem whose only annotation is removed reverts to bronze."""
    kb = KnowledgeBaseAnnotation.objects.create(
        problem=non_user_problem,
        entity1="dog",
        entity2="pooch",
        relationship=KnowledgeBaseAnnotation.Relationship.EQUAL,
    )
    kb.delete()

    assert non_user_problem.status == Problem.Status.BRONZE


@pytest.mark.django_db
def test_status_serialized(db, non_user_problem):
    """The status field is correctly serialized."""
    from problem.serializers import ProblemSerializer

    serializer = ProblemSerializer(non_user_problem)
    assert serializer.data["status"] == Problem.Status.BRONZE
    assert serializer.data["gold"] is False


@pytest.mark.django_db
def test_problem_sentence_usages_serialized(
    db, user_problem, non_user_problem, premise_sentence
):
    """Sentence usages include the problem dataset and their role."""
    from problem.serializers import ProblemSerializer

    hypothesis_problem = Problem.objects.create(
        dataset=Problem.Dataset.FRACAS,
        hypothesis=premise_sentence,
        extra_data={},
    )

    data = ProblemSerializer(non_user_problem).data

    assert data["premises"][0]["relatedProblems"] == [
        {
            "id": user_problem.pk,
            "dataset": Problem.Dataset.USER,
            "isHypothesis": False,
        },
        {
            "id": non_user_problem.pk,
            "dataset": Problem.Dataset.SICK,
            "isHypothesis": False,
        },
        {
            "id": hypothesis_problem.pk,
            "dataset": Problem.Dataset.FRACAS,
            "isHypothesis": True,
        },
    ]
    assert data["hypothesis"]["relatedProblems"] == [
        {
            "id": user_problem.pk,
            "dataset": Problem.Dataset.USER,
            "isHypothesis": True,
        },
        {
            "id": non_user_problem.pk,
            "dataset": Problem.Dataset.SICK,
            "isHypothesis": True,
        },
    ]
