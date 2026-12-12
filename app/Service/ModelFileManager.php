<?php

declare(strict_types=1);

namespace App\Service;

use App\Helper\Translit;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Storage;

class ModelFileManager
{
    public const string DIR_COMMON_MODEL = 'model';
    public const string DIR_BAZIS = 'bazis';
    public const string DIR_BLENDER = 'blender';

    public function uploadBazisFile(string $id, UploadedFile $file): string
    {
        $dirPath = $this->getDirPath($id, self::DIR_BAZIS);
        $transFileName = Translit::fileName($file);

        return Storage::putFileAs($dirPath, $file, $transFileName);
    }

    private function getDirPath(string $id, string $dir): string
    {
        return self::DIR_COMMON_MODEL . '/' . $id . '/' . $dir;
    }
}
