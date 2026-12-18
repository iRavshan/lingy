from django.contrib import admin

from .models import Lesson, LessonCompletion, Letter, Topic, Unit, Word


@admin.register(Letter)
class LetterAdmin(admin.ModelAdmin):
    list_display = ('letter', 'order', 'type', 'word')
    list_editable = ('order',)


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'emoji', 'order')
    list_editable = ('order',)


@admin.register(Word)
class WordAdmin(admin.ModelAdmin):
    list_display = ('word', 'topic', 'order', 'video')
    list_filter = ('topic',)
    search_fields = ('word',)


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 0


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ('title', 'order')
    inlines = [LessonInline]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ('key', 'title', 'unit', 'kind', 'xp', 'order')
    list_filter = ('unit', 'kind')


@admin.register(LessonCompletion)
class LessonCompletionAdmin(admin.ModelAdmin):
    list_display = ('user', 'lesson', 'xp_earned', 'best_score', 'attempts', 'completed_at')
    list_filter = ('lesson',)
