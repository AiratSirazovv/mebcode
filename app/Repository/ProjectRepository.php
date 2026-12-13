<?php

declare(strict_types=1);

namespace App\Repository;

use App\Enum\ModelStatus;
use App\Models\Project;

/**
 * @see Project
 */
class ProjectRepository
{
    public function findById(string $id): ?Project
    {
        return Project::query()->find($id);
    }

    public function findByCompanyIdAndName(string $companyId, string $projectName): ?Project
    {
        return Project::query()->where([
//            'company_id' => $companyId,
            'name' => $projectName,
        ])->first();
    }

    public function createOrUpdate(string $companyId, string $projectName, string $modelFileOriginalName): Project
    {
        return Project::query()->updateOrCreate(
            [
                'name' => $projectName,
            ],
            [
//            'company_id' => $companyId,
                'name' => $projectName,
                'model_file_original_name' => $modelFileOriginalName,
                'status' => ModelStatus::Queued,
            ]
        );
    }

    public function setModelFile(Project $project, string $modelFilePath, bool $isUpdated): Project
    {
        if ($isUpdated) {
            $project->touch();
        }

        $project->model_file_path = $modelFilePath;
        $project->status = ModelStatus::Queued;
        $project->save();

        return $project;
    }

    public function updateStatus(Project $project, ModelStatus $status): Project
    {
        $project->status = $status;
        $project->save();

        return $project;
    }
}
