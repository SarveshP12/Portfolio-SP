#include <stdlib.h>
#include <string.h>
#include "buffer.h"

struct buffer *buffer_new(size_t capacity) {
    struct buffer *b = malloc(sizeof(struct buffer));
    b->data = calloc(capacity, 1);
    b->capacity = capacity;
    return b;
}

void buffer_append(struct buffer *b, const char *text) {
    strncat(b->data, text, b->capacity - strlen(b->data) - 1);
}

void buffer_free(struct buffer *b) {
    free(b->data);
    free(b);
}
