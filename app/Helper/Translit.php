<?php

declare(strict_types=1);

namespace App\Helper;

use Illuminate\Http\UploadedFile;
use Illuminate\Support\Str;

class Translit
{
    public static function fileName(UploadedFile $file): string
    {
        $original = pathinfo($file->getClientOriginalName(), PATHINFO_FILENAME);
        $ext = strtolower($file->getClientOriginalExtension());

        $slug = Str::slug($original);
        if ('' === $slug) {
            $slug = 'file_' . Str::random(8);
        }

        return $ext ? "{$slug}.{$ext}" : $slug;
    }
}
