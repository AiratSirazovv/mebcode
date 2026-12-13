<?php

declare(strict_types=1);

namespace App\Http\Controllers;

use App\Repository\ProjectRepository;
use Illuminate\Support\Facades\Storage;
use Illuminate\View\View;
use Symfony\Component\HttpKernel\Exception\NotFoundHttpException;

class ProjectController extends Controller
{
    public function __construct(private readonly ProjectRepository $projectRepository)
    {

    }

    public function modelViewer(string $projectId): View
    {
        $project = $this->projectRepository->findById($projectId);
        if (!$project) {
            throw new NotFoundHttpException();
        }

        $url = Storage::url('model/01m9qb1gvmznbeagnqjpsaw5tq/glb/skaf-2.glb');

        return view('project.model_viewer', [
            'modelUrl' => $url,
        ]);
    }
}
