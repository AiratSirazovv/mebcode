<?php

declare(strict_types=1);

namespace App\Repository;

use App\Models\Project;

/**
 * @see Project
 */
class ProjectRepository
{
    public function create(string $name, ?string $modelFilePath = null): Project
    {
        return Project::query()->create([
           'name' => $name,
           'model_file_path' => $modelFilePath,
        ]);
    }
}
