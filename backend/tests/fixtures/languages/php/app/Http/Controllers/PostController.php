<?php

namespace App\Http\Controllers;

use App\Models\Post;

/**
 * Handles blog posts.
 */
class PostController extends Controller
{
    public function index()
    {
        return $this->render(Post::all());
    }

    public function store()
    {
        $key = getenv('POSTS_KEY');
        $post = new Post();
        $post->save();
        return $this->render($post);
    }

    private function render($data)
    {
        return json_encode($data);
    }
}
