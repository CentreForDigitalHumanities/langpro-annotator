import { vi, type MockedObject } from "vitest";
import { ComponentFixture, TestBed } from "@angular/core/testing";

import { isUserAddedKbItem, ProblemDetailsComponent } from "./problem-details.component";
import { Dataset, EntailmentLabel, KnowledgeBaseItem, KnowledgeBaseRelationship, Problem, ProblemStatus } from "@/types";
import { provideHttpClient } from "@angular/common/http";
import { NgbActiveModal } from "@ng-bootstrap/ng-bootstrap";

const createMockProblem = (
    id: number,
    dataset: Dataset,
    entailmentLabel: EntailmentLabel,
    hidden = false,
    extraData: any = {},
): Problem => ({
    id,
    base: null,
    hidden,
    dataset,
    entailmentLabel,
    premises: [{ text: "premise", relatedProblems: [] }],
    hypothesis: { text: "hypothesis", relatedProblems: [] },
    extraData,
    kbAnnotations: [],
    labelAnnotations: [],
    annotationEvents: [],
    gold: false,
    status: ProblemStatus.BRONZE,
    langproPrediction: null,
    usedKbItems: [],
});

describe("ProblemDetailsComponent", () => {
    let component: ProblemDetailsComponent;
    let fixture: ComponentFixture<ProblemDetailsComponent>;
    let mockActiveModal: MockedObject<NgbActiveModal>;

    beforeEach(async () => {
        mockActiveModal = {
            close: vi.fn().mockName("NgbActiveModal.close"),
            dismiss: vi.fn().mockName("NgbActiveModal.dismiss")
        } as MockedObject<NgbActiveModal>;


        await TestBed.configureTestingModule({
            imports: [ProblemDetailsComponent],
            providers: [
                provideHttpClient(),
                { provide: NgbActiveModal, useValue: mockActiveModal }
            ]
        }).compileComponents();

        fixture = TestBed.createComponent(ProblemDetailsComponent);
        component = fixture.componentInstance;
        const componentRef = fixture.componentRef;
        componentRef.setInput("problem", createMockProblem(
            1,
            Dataset.SICK,
            EntailmentLabel.ENTAILMENT
        ));
        componentRef.setInput("langproPrediction", null);
        componentRef.setInput("usedKBItems", []);
        fixture.detectChanges();
    });

    it("should create", () => {
        expect(component).toBeTruthy();
    });

    describe("with SICK dataset problem", () => {
        beforeEach(() => {
            const problem = createMockProblem(
                1,
                Dataset.SICK,
                EntailmentLabel.ENTAILMENT,
            );
            fixture.componentRef.setInput("problem", problem);
            fixture.detectChanges();
        });

        it("should extract correct problem details", () => {
            expect(component.problemDetails()).toEqual({
                problemId: "1",
                baseProblemId: null,
                dataset: Dataset.SICK,
                entailmentLabel: EntailmentLabel.ENTAILMENT,
                section: null,
                subsection: null,
                comment: null,
                labelAnnotations: [],
            });
        });

        it("should compute sectionString as null", () => {
            expect(component.sectionString()).toBeNull();
        });
    });

    describe("with FRACAS dataset problem", () => {
        beforeEach(() => {
            const problem = createMockProblem(
                2,
                Dataset.FRACAS,
                EntailmentLabel.CONTRADICTION,
                false,
                {
                    sectionName: "Quantifiers",
                    subsectionName: "Some",
                    note: "A test note",
                },
            );
            fixture.componentRef.setInput("problem", problem);
            fixture.detectChanges();
        });

        it("should extract correct problem details", () => {
            expect(component.problemDetails()).toEqual({
                problemId: "2",
                baseProblemId: null,
                dataset: Dataset.FRACAS,
                entailmentLabel: EntailmentLabel.CONTRADICTION,
                section: "Quantifiers",
                subsection: "Some",
                comment: "A test note",
                labelAnnotations: [],
            });
        });

        it("should compute sectionString with section and subsection", () => {
            expect(component.sectionString()).toBe("Quantifiers | Some");
        });
    });

    describe("sectionString computation", () => {
        it("should show only section when subsection is null", () => {
            const problem = createMockProblem(
                5,
                Dataset.FRACAS,
                EntailmentLabel.ENTAILMENT,
                false,
                { sectionName: "SectionOnly" },
            );
            fixture.componentRef.setInput("problem", problem);
            fixture.detectChanges();
            expect(component.sectionString()).toBe("SectionOnly");
        });

        it("should show only subsection when section is null", () => {
            const problem = createMockProblem(
                6,
                Dataset.FRACAS,
                EntailmentLabel.ENTAILMENT,
                false,
                { subsectionName: "SubsectionOnly" },
            );
            fixture.componentRef.setInput("problem", problem);
            fixture.detectChanges();
            expect(component.sectionString()).toBe("SubsectionOnly");
        });
    });

    it('should show the alert banner only when the problem is hidden', () => {
        const getAlert = () =>
            fixture.nativeElement.querySelector('[role="alert"]');

        expect(getAlert()).toBeNull();

        const problem = createMockProblem(
            7,
            Dataset.SNLI,
            EntailmentLabel.NEUTRAL,
            true
        );

        fixture.componentRef.setInput('problem', problem);
        fixture.detectChanges();

        expect(getAlert()).not.toBeNull();
    });

    describe('used KB item provenance differentiation', () => {
        const userSubset: KnowledgeBaseItem = {
            entity1: 'Frodo',
            relationship: KnowledgeBaseRelationship.SUBSET,
            entity2: 'Hobbit',
        };
        const userEqual: KnowledgeBaseItem = {
            entity1: 'car',
            relationship: KnowledgeBaseRelationship.EQUAL,
            entity2: 'automobile',
        };
        const userDisjoint: KnowledgeBaseItem = {
            entity1: 'cat',
            relationship: KnowledgeBaseRelationship.DISJOINT,
            entity2: 'dog',
        };

        it('matches user KB items with case/whitespace normalization and symmetry', () => {
            const list = [userSubset, userEqual, userDisjoint];
            expect(isUserAddedKbItem({ entity1: ' frodo ', relationship: KnowledgeBaseRelationship.SUBSET, entity2: 'HOBBIT' }, list)).toBe(true);
            expect(isUserAddedKbItem({ entity1: 'automobile', relationship: KnowledgeBaseRelationship.EQUAL, entity2: 'car' }, list)).toBe(true);
            expect(isUserAddedKbItem({ entity1: 'dog', relationship: KnowledgeBaseRelationship.DISJOINT, entity2: 'cat' }, list)).toBe(true);
            expect(isUserAddedKbItem({ entity1: 'Hobbit', relationship: KnowledgeBaseRelationship.SUBSET, entity2: 'Frodo' }, list)).toBe(false);
            expect(isUserAddedKbItem({ entity1: 'Frodo', relationship: KnowledgeBaseRelationship.EQUAL, entity2: 'Hobbit' }, list)).toBe(false);
            expect(isUserAddedKbItem({ entity1: 'tree', relationship: KnowledgeBaseRelationship.SUBSET, entity2: 'plant' }, list)).toBe(false);
        });

        it('distinguishes user-added and Wordnet/LangPro used KB badges from problem.kbAnnotations', () => {
            const problem = createMockProblem(8, Dataset.SICK, EntailmentLabel.ENTAILMENT);
            problem.kbAnnotations = [{
                ...userSubset,
                id: 1,
                problem: 8,
                notes: '',
                removable: true,
                annotationKind: 'knowledgeBase',
            }];
            fixture.componentRef.setInput('problem', problem);
            fixture.componentRef.setInput('usedKBItems', [
                userSubset,
                { entity1: 'tree', relationship: KnowledgeBaseRelationship.SUBSET, entity2: 'plant' },
            ]);
            fixture.detectChanges();

            const badges: NodeListOf<HTMLSpanElement> = fixture.nativeElement.querySelectorAll('la-kb-item-badge span.label-pill');
            expect(badges.length).toBe(2);
            expect(badges[0].classList.contains('kb-item-user')).toBe(true);
            expect(badges[0].querySelector('.kb-item-user-marker')).not.toBeNull();
            expect(badges[1].classList.contains('kb-item-wordnet')).toBe(true);
            expect(badges[1].querySelector('.kb-item-user-marker')).toBeNull();
        });

        it('prefers explicit userKBItems input over problem.kbAnnotations for unsaved edits', () => {
            const problem = createMockProblem(9, Dataset.SICK, EntailmentLabel.ENTAILMENT);
            fixture.componentRef.setInput('problem', problem);
            fixture.componentRef.setInput('userKBItems', [userEqual]);
            fixture.componentRef.setInput('usedKBItems', [
                { entity1: 'automobile', relationship: KnowledgeBaseRelationship.EQUAL, entity2: 'car' },
            ]);
            fixture.detectChanges();

            const badge: HTMLSpanElement = fixture.nativeElement.querySelector('la-kb-item-badge span.label-pill');
            expect(badge.classList.contains('kb-item-user')).toBe(true);
        });
    });
});
