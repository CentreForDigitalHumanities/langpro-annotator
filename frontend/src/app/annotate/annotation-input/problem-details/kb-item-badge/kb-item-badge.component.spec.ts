import { ComponentFixture, TestBed } from '@angular/core/testing';

import { KnowledgeBaseRelationship } from '@/types';
import { KbItemBadgeComponent } from './kb-item-badge.component';

describe('KbItemBadgeComponent', () => {
    let component: KbItemBadgeComponent;
    let fixture: ComponentFixture<KbItemBadgeComponent>;

    beforeEach(async () => {
        await TestBed.configureTestingModule({
            imports: [KbItemBadgeComponent]
        })
            .compileComponents();

        fixture = TestBed.createComponent(KbItemBadgeComponent);
        component = fixture.componentInstance;
        const componentRef = fixture.componentRef;
        componentRef.setInput(
            'usedKbItem',
            {
                "entity1": "Frodo",
                "relationship": "subset",
                "entity2": "Hobbit"
            }
        );
        fixture.detectChanges();
    });

    it('should create', () => {
        expect(component).toBeTruthy();
    });

    it('renders muted Wordnet/LangPro styling without diamond marker by default', () => {
        const cases = [
            { relationship: KnowledgeBaseRelationship.EQUAL, mutedClass: 'kb-item-equal', vibrantClass: 'bg-primary' },
            { relationship: KnowledgeBaseRelationship.SUBSET, mutedClass: 'kb-item-subset', vibrantClass: 'bg-success' },
            { relationship: KnowledgeBaseRelationship.DISJOINT, mutedClass: 'kb-item-disjoint', vibrantClass: 'bg-danger' },
        ];

        for (const { relationship, mutedClass, vibrantClass } of cases) {
            fixture.componentRef.setInput('usedKbItem', {
                entity1: 'dog',
                relationship,
                entity2: 'animal',
            });
            fixture.componentRef.setInput('isUserAdded', false);
            fixture.detectChanges();

            const badge: HTMLSpanElement = fixture.nativeElement.querySelector('span.label-pill');
            expect(badge.classList.contains('kb-item-wordnet')).toBe(true);
            expect(badge.classList.contains(mutedClass)).toBe(true);
            expect(badge.classList.contains(vibrantClass)).toBe(false);
            expect(badge.querySelector('.kb-item-user-marker')).toBeNull();
            expect(badge.getAttribute('title')).toBe('Wordnet/LangPro KB item');
            expect(badge.textContent).toContain('(Wordnet/LangPro)');
        }
    });

    it('renders vibrant color and diamond marker for user-added KB items', () => {
        const cases = [
            { relationship: KnowledgeBaseRelationship.EQUAL, vibrantClass: 'bg-primary' },
            { relationship: KnowledgeBaseRelationship.SUBSET, vibrantClass: 'bg-success' },
            { relationship: KnowledgeBaseRelationship.DISJOINT, vibrantClass: 'bg-danger' },
        ];

        for (const { relationship, vibrantClass } of cases) {
            fixture.componentRef.setInput('usedKbItem', {
                entity1: 'Frodo',
                relationship,
                entity2: 'Hobbit',
            });
            fixture.componentRef.setInput('isUserAdded', true);
            fixture.detectChanges();

            const badge: HTMLSpanElement = fixture.nativeElement.querySelector('span.label-pill');
            expect(badge.classList.contains(vibrantClass)).toBe(true);
            expect(badge.classList.contains('kb-item-user')).toBe(true);
            expect(badge.classList.contains('kb-item-wordnet')).toBe(false);
            const marker: HTMLSpanElement | null = badge.querySelector('.kb-item-user-marker');
            expect(marker).not.toBeNull();
            expect(marker?.textContent?.trim()).toBe('◆');
            expect(marker?.getAttribute('aria-hidden')).toBe('true');
            expect(badge.getAttribute('title')).toBe('User-added KB item');
            expect(badge.textContent).toContain('(user-added)');
        }
    });
});
