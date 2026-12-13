<?php

declare(strict_types=1);

namespace App\Http\Controllers\Api\v1;

use App\Http\Controllers\Controller;
use App\Models\Project;
use App\Repository\ProjectRepository;
use App\Service\Dispatcher\B3d2ObjDispatcher;
use App\Service\ModelFileManager;
use Illuminate\Http\Request;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpKernel\Exception\NotFoundHttpException;

class ProjectController extends Controller
{
    public function __construct(
        private readonly ProjectRepository $projectRepository,
        private readonly ModelFileManager $fileManager,
        private readonly B3d2ObjDispatcher $b3d2ObjDispatcher,
    ) {
    }

    public function check(Request $request): JsonResponse
    {
        $request->validate([
            'name' => 'required|string',
        ]);

        $project = $this->projectRepository->findByCompanyIdAndName(
            'abc',
            $request->input('name'),
        );

        if (!$project) {
            throw new NotFoundHttpException();
        }

        return new JsonResponse([
            'projectName' => $project->name,
            'projectUrl' => '/admin/projects/' . $project->id,
            'modelViewerUrl' => '/model/viewer/' . $project->id,
        ]);
    }

    public function uploadModel(Request $request): JsonResponse
    {
        $request->validate([
            'modelFile' => 'required|file|mimetypes:application/octet-stream',
        ]);

        $file = $request->file('modelFile');
        $project = $this->saveTransactional($file);

        return new JsonResponse([
            'projectName' => $project->name,
            'projectUrl' => '/admin/projects/' . $project->id,
            'modelViewerUrl' => '/model/viewer/' . $project->id,
        ]);
    }

    private function saveTransactional(UploadedFile $file): Project
    {
        return DB::transaction(function () use ($file) {
            $projectName = pathinfo($file->getClientOriginalName(), PATHINFO_FILENAME);
            $project = $this->projectRepository->createOrUpdate(
                'abc',
                $projectName,
                $file->getClientOriginalName()
            );

            $filePath = $this->fileManager->uploadBazisFile($project->id, $file);
            $this->projectRepository->setModelFile(
                $project,
                $filePath,
                !$project->wasRecentlyCreated
            );

            $this->b3d2ObjDispatcher->dispatch($project);

            return $project;
        });
    }
}
