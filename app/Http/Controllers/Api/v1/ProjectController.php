<?php

declare(strict_types=1);

namespace App\Http\Controllers\Api\v1;

use App\Http\Controllers\Controller;
use App\Repository\ProjectRepository;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\JsonResponse;

class ProjectController extends Controller
{
    public function __construct(
        private readonly ProjectRepository $projectRepository
    ) {
    }

    public function uploadModel(Request $request): JsonResponse
    {
        $request->validate([
            'model_file_path' => 'required|file|mimetypes:application/zip',
        ]);

//        $filePath = $request->file('file')->store('uploads');

        $filePath = $request->file('modelFile');

        $this->projectRepository->create('Hello', 'path');

        return new JsonResponse([]);
    }
}
