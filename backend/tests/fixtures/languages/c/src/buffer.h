#ifndef BUFFER_H
#define BUFFER_H
#include <stddef.h>

struct buffer {
    char *data;
    size_t capacity;
};

struct buffer *buffer_new(size_t capacity);
void buffer_append(struct buffer *b, const char *text);
void buffer_free(struct buffer *b);

#endif
